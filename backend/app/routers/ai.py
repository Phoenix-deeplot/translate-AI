import json
from typing import Literal, Optional
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..config import APP_MODE
from ..database import get_db
from ..services.llm import call_llm_json, list_llm_profiles
from ..services.nlp import lemmatize_en, normalize_semantic_cache_text
from ..services.ratelimit import consume_trial_quota

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


class BatchGlossItem(BaseModel):
    lemma: str
    context: str = ""


class BatchGlossRequest(BaseModel):
    words: list[BatchGlossItem]


class WordContextRequest(BaseModel):
    word: str
    sentence: str


class ParagraphAIRequest(BaseModel):
    paragraph_id: int
    text: str
    mode: Literal["translate", "analyze"] = "translate"
    domain: str = "general"


class SelectionAIRequest(BaseModel):
    selection: str
    context: str = ""
    mode: Literal["translate", "phrase"] = "translate"


@router.get("/models")
def get_models():
    return list_llm_profiles()


@router.post("/batch-gloss")
def batch_gloss(payload: BatchGlossRequest):
    if APP_MODE == "web_trial":
        return {"updated": {}, "skipped": "web_trial"}
    if not payload.words:
        return {"updated": {}}

    # Deduplicate and limit batch size
    unique_words = []
    seen = set()
    for item in payload.words[:25]:
        lem = lemmatize_en(item.lemma) or item.lemma.lower().strip()
        if lem and lem not in seen:
            seen.add(lem)
            unique_words.append({"lemma": lem, "context": item.context[:240]})

    system_prompt = (
        "You are an English-Chinese lexicographer. Return valid JSON ONLY. "
        "For each English word, provide a very concise 2-5 character Simplified Chinese meaning (zh_short), "
        "IPA phonetic if known, and estimated CEFR level (A1-C2). "
        'Output format: {"glosses": {"word": {"zh_short": "简短释义", "phonetic": "/.../", "cefr": "C1"}}}'
    )
    user_prompt = json.dumps({"words": unique_words}, ensure_ascii=False)

    try:
        res = call_llm_json("batch_gloss", system_prompt, user_prompt)
    except Exception as exc:
        return {"updated": {}, "error": str(exc)}

    glosses = res.get("glosses", {})
    if isinstance(glosses, dict) and glosses:
        with get_db() as conn:
            for lemma, info in glosses.items():
                if not isinstance(info, dict):
                    continue
                zh_short = str(info.get("zh_short", "")).strip()
                if not zh_short:
                    continue
                conn.execute(
                    """
                    INSERT OR IGNORE INTO dictionary_entries (lemma, phonetic, pos, zh_short, zh_detail, cefr, source)
                    VALUES (?, ?, '', ?, '', ?, 'ai_gloss')
                    """,
                    (
                        lemma.lower().strip(),
                        str(info.get("phonetic", "")),
                        zh_short,
                        str(info.get("cefr", "")),
                    ),
                )
    return {"updated": glosses, "model": res.get("_model", "")}


@router.post("/word-context")
def analyze_word_in_context(payload: WordContextRequest, request: Request):
    remaining = consume_trial_quota(request)
    lemma = lemmatize_en(payload.word) or payload.word.lower().strip()
    system_prompt = (
        "You are a contextual English reading assistant. Return valid JSON ONLY. "
        "Explain the target word specifically in the given English sentence using concise Simplified Chinese. "
        'Output format: {"lemma": "...", "pos": "n./v./adj.", "contextual_meaning": "简短语境义", '
        '"explanation": "结合句意的清晰解释", "is_domain_term": false}'
    )
    user_prompt = json.dumps(
        {"word": payload.word, "lemma": lemma, "sentence": payload.sentence[:600]},
        ensure_ascii=False,
    )
    try:
        res = call_llm_json("word_context", system_prompt, user_prompt)
        res["trial_remaining"] = remaining
        return res
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/paragraph")
def analyze_paragraph_ai(payload: ParagraphAIRequest, request: Request):
    remaining = consume_trial_quota(request)
    if payload.mode == "translate":
        system_prompt = (
            "You are an expert English-to-Chinese translator specializing in economics, finance, policy, and technology. "
            "Return valid JSON ONLY. Translate the paragraph into fluent, accurate Simplified Chinese. "
            'Output format: {"translation": "中文译文"}'
        )
        task = "paragraph_translate"
    else:
        system_prompt = (
            "You are an analytical reading assistant. Return valid JSON ONLY. "
            "Analyze the paragraph in Simplified Chinese: extract the core point, break down the hardest sentence's "
            "grammatical skeleton (subject-verb-object / clauses), and explain key domain concepts if any. "
            'Output format: {"core_point": "核心观点", "hard_sentence": "原句", '
            '"syntax_breakdown": "句法主干拆解", "domain_concepts": [{"term": "...", "explanation": "..."}]}'
        )
        task = "paragraph_analyze"

    user_prompt = json.dumps(
        {"domain": payload.domain, "text": payload.text[:2500]},
        ensure_ascii=False,
    )
    try:
        res = call_llm_json(task, system_prompt, user_prompt)
        res["trial_remaining"] = remaining
        return res
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))


class SemanticParagraphItem(BaseModel):
    paragraph_id: int
    text: str


class ParagraphSemanticRequest(BaseModel):
    paragraphs: list[SemanticParagraphItem]
    domain: str = "general"


class PredictionFeedbackRequest(BaseModel):
    event_type: Literal[
        "false_positive",
        "false_negative",
        "escalate_sentence",
        "pulse_too_many",
        "pulse_just_right",
        "pulse_too_hard",
    ]
    lemma: str = ""
    document_id: Optional[int] = None
    paragraph_id: Optional[int] = None
    zipf: float = 0.0


@router.post("/paragraph-semantic")
def prefetch_paragraph_semantic(payload: ParagraphSemanticRequest):
    if APP_MODE == "web_trial":
        return {"processed": 0, "skipped": "web_trial"}

    system_prompt = (
        "You are a precision English reading analysis engine. Return valid JSON ONLY.\n"
        "Analyze the given English paragraph for an intermediate-to-advanced Chinese reader.\n"
        "1. Extract key vocabulary, idioms, domain terms, and polysemous traps ('units') where contextual meaning matters.\n"
        "   For each unit, use discrete 1-3 ratings (1=low, 2=medium, 3=high):\n"
        "   - importance: how critical it is for understanding the sentence\n"
        "   - guessability: how easily a reader can infer it from context\n"
        "   - misunderstanding_risk: 3 if surface words look familiar but contextual/idiomatic meaning differs (e.g. 'instrument', 'anything but', 'account for')\n"
        "2. For complex or long sentences (complexity >= 2), provide chunk boundaries ('chunks') and a concise <=15-char Simplified Chinese 'backbone' (core S-V-O meaning).\n"
        'Output JSON format: {"units": [{"text": "...", "lemma": "...", "gloss": "2-6字语境义", '
        '"type": "vocab|idiom|polysemy|term", "importance": 3, "guessability": 1, "misunderstanding_risk": 1}], '
        '"sentences": [{"text": "...", "complexity": 3, "chunks": ["chunk1", "chunk2"], "backbone": "简短主干"}]}'
    )

    processed = 0
    errors: list[str] = []
    for item in payload.paragraphs[:6]:
        clean_text = item.text.strip()
        if len(clean_text.split()) < 6:
            continue
        norm_text = normalize_semantic_cache_text(clean_text)
        user_prompt = json.dumps(
            {"domain": payload.domain, "text": clean_text[:2500]},
            ensure_ascii=False,
        )
        try:
            call_llm_json("paragraph_semantic", system_prompt, user_prompt, cache_text=norm_text)
            processed += 1
        except Exception as exc:
            errors.append(str(exc))
            break

    return {"processed": processed, "error": errors[0] if errors else ""}


@router.post("/feedback")
def submit_prediction_feedback(payload: PredictionFeedbackRequest):
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO prediction_feedback (event_type, lemma, document_id, paragraph_id, zipf)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.event_type,
                payload.lemma.lower().strip(),
                payload.document_id,
                payload.paragraph_id,
                payload.zipf,
            ),
        )

        profile = conn.execute(
            "SELECT vocab_offset, annotation_density FROM user_profile WHERE user_id = 'default'"
        ).fetchone()
        if profile:
            offset = int(profile["vocab_offset"] or 0)
            density = float(profile["annotation_density"] or 0.08)

            if payload.event_type == "false_positive":
                # System annotated a word user already knows -> nudge effective vocab slightly higher
                offset = min(2500, offset + 40)
            elif payload.event_type == "false_negative":
                # User had to look up an unannotated word -> nudge effective vocab slightly lower
                offset = max(-2000, offset - 60)
            elif payload.event_type == "pulse_too_many":
                density = max(0.03, round(density - 0.02, 3))
                offset = min(2500, offset + 250)
            elif payload.event_type == "pulse_too_hard":
                density = min(0.16, round(density + 0.02, 3))
                offset = max(-2000, offset - 250)

            conn.execute(
                """
                UPDATE user_profile
                SET vocab_offset = ?, annotation_density = ?, updated_at = datetime('now')
                WHERE user_id = 'default'
                """,
                (offset, density),
            )

    return {"ok": True}


@router.post("/selection")
def analyze_selection(payload: SelectionAIRequest, request: Request):
    remaining = consume_trial_quota(request)
    if payload.mode == "translate":
        system_prompt = (
            "You are a concise English-to-Chinese translator. Return valid JSON ONLY. "
            'Output format: {"translation": "中文译文"}'
        )
        task = "selection_translate"
    else:
        system_prompt = (
            "You are an English reading assistant. Return valid JSON ONLY. "
            "Explain the selected English phrase or idiom in its sentence context in concise Simplified Chinese. "
            'Output format: {"phrase": "...", "meaning": "简短中文含义", "explanation": "语境与用法说明"}'
        )
        task = "selection_phrase"

    user_prompt = json.dumps(
        {"selection": payload.selection[:800], "context": payload.context[:600]},
        ensure_ascii=False,
    )
    try:
        res = call_llm_json(task, system_prompt, user_prompt)
        res["trial_remaining"] = remaining
        return res
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))


class SemanticParagraphItem(BaseModel):
    paragraph_id: int
    text: str


class ParagraphSemanticRequest(BaseModel):
    paragraphs: list[SemanticParagraphItem]
    domain: str = "general"


class PredictionFeedbackRequest(BaseModel):
    event_type: Literal[
        "false_positive",
        "false_negative",
        "escalate_sentence",
        "pulse_too_many",
        "pulse_just_right",
        "pulse_too_hard",
    ]
    lemma: str = ""
    document_id: Optional[int] = None
    paragraph_id: Optional[int] = None
    zipf: float = 0.0


@router.post("/paragraph-semantic")
def prefetch_paragraph_semantic(payload: ParagraphSemanticRequest):
    if APP_MODE == "web_trial":
        return {"processed": 0, "skipped": "web_trial"}

    system_prompt = (
        "You are a precision English reading analysis engine. Return valid JSON ONLY.\n"
        "Analyze the given English paragraph for an intermediate-to-advanced Chinese reader.\n"
        "1. Extract key vocabulary, idioms, domain terms, and polysemous traps ('units') where contextual meaning matters.\n"
        "   For each unit, use discrete 1-3 ratings (1=low, 2=medium, 3=high):\n"
        "   - importance: how critical it is for understanding the sentence\n"
        "   - guessability: how easily a reader can infer it from context\n"
        "   - misunderstanding_risk: 3 if surface words look familiar but contextual/idiomatic meaning differs (e.g. 'instrument', 'anything but', 'account for')\n"
        "2. For complex or long sentences (complexity >= 2), provide chunk boundaries ('chunks') and a concise <=15-char Simplified Chinese 'backbone' (core S-V-O meaning).\n"
        'Output JSON format: {"units": [{"text": "...", "lemma": "...", "gloss": "2-6字语境义", '
        '"type": "vocab|idiom|polysemy|term", "importance": 3, "guessability": 1, "misunderstanding_risk": 1}], '
        '"sentences": [{"text": "...", "complexity": 3, "chunks": ["chunk1", "chunk2"], "backbone": "简短主干"}]}'
    )

    processed = 0
    errors: list[str] = []
    for item in payload.paragraphs[:6]:
        clean_text = item.text.strip()
        if len(clean_text.split()) < 6:
            continue
        norm_text = normalize_semantic_cache_text(clean_text)
        user_prompt = json.dumps(
            {"domain": payload.domain, "text": clean_text[:2500]},
            ensure_ascii=False,
        )
        try:
            call_llm_json("paragraph_semantic", system_prompt, user_prompt, cache_text=norm_text)
            processed += 1
        except Exception as exc:
            errors.append(str(exc))
            break

    return {"processed": processed, "error": errors[0] if errors else ""}


@router.post("/feedback")
def submit_prediction_feedback(payload: PredictionFeedbackRequest):
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO prediction_feedback (event_type, lemma, document_id, paragraph_id, zipf)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.event_type,
                payload.lemma.lower().strip(),
                payload.document_id,
                payload.paragraph_id,
                payload.zipf,
            ),
        )

        profile = conn.execute(
            "SELECT vocab_offset, annotation_density FROM user_profile WHERE user_id = 'default'"
        ).fetchone()
        if profile:
            offset = int(profile["vocab_offset"] or 0)
            density = float(profile["annotation_density"] or 0.08)

            if payload.event_type == "false_positive":
                # System annotated a word user already knows -> nudge effective vocab slightly higher
                offset = min(2500, offset + 40)
            elif payload.event_type == "false_negative":
                # User had to look up an unannotated word -> nudge effective vocab slightly lower
                offset = max(-2000, offset - 60)
            elif payload.event_type == "pulse_too_many":
                density = max(0.03, round(density - 0.02, 3))
                offset = min(2500, offset + 250)
            elif payload.event_type == "pulse_too_hard":
                density = min(0.16, round(density + 0.02, 3))
                offset = max(-2000, offset - 250)

            conn.execute(
                """
                UPDATE user_profile
                SET vocab_offset = ?, annotation_density = ?, updated_at = datetime('now')
                WHERE user_id = 'default'
                """,
                (offset, density),
            )

    return {"ok": True}
