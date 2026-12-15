import hashlib
import json
import math
import re
import sqlite3
from typing import Any, Optional

import simplemma
from wordfreq import zipf_frequency

from .dictionary import batch_lookup_words

WORD_RE = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*")
SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?\n]*")


def normalize_semantic_cache_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


_POS_PREFIX_RE = re.compile(r"^(?:[a-z]+\.\s*)+", re.IGNORECASE)


def _clean_inline_gloss(raw: str, max_len: int = 6) -> str:
    """Strip POS tags (vt./n./adj.) and keep only the first concise Chinese sense for inline display."""
    s = (raw or "").strip()
    if not s:
        return ""
    s = _POS_PREFIX_RE.sub("", s).strip()
    # Split on common Chinese/English delimiters and take the first meaningful segment
    first = re.split(r"[;；,，/、]", s)[0].strip()
    if not first:
        first = s
    # Remove parenthetical notes if too long
    if len(first) > max_len:
        no_paren = re.sub(r"[（(][^）)]*[）)]", "", first).strip()
        if no_paren:
            first = no_paren
    return first[:max_len] if len(first) > max_len else first

STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would", "can",
    "could", "should", "may", "might", "must", "shall", "it", "its", "this",
    "that", "these", "those", "he", "she", "they", "we", "you", "i", "me", "him",
    "her", "them", "us", "my", "your", "his", "their", "our", "not", "no", "so",
    "than", "too", "very", "just", "also", "more", "most", "such", "only",
}

SUFFIX_RULES = ("ation", "ment", "ness", "able", "ible", "ical", "ally", "ing", "tion", "al", "ly", "ed", "er")
PREFIX_RULES = ("sub", "macro", "micro", "over", "under", "inter", "re", "un")


def vocab_size_to_zipf_threshold(vocab_size: int) -> float:
    clamped = max(500, min(30000, vocab_size))
    return round(7.25 - 0.67 * math.log10(clamped), 2)


def lemmatize_en(surface: str) -> str:
    clean = surface.lower().strip("'-")
    if not clean:
        return ""
    lemma = simplemma.lemmatize(clean, lang="en")
    return lemma.lower()


def _effective_zipf(surface: str, lemma: str) -> float:
    """
    Compute effective familiarity Zipf score.
    Transparent derivatives (e.g. 'regional' -> 'region', 'technological' -> 'technology')
    receive a familiarity boost because readers can infer them from their root.
    """
    base_z = zipf_frequency(lemma, "en") or zipf_frequency(surface.lower(), "en")
    if base_z == 0.0:
        return 0.0

    best_root_z = base_z
    for suf in SUFFIX_RULES:
        if lemma.endswith(suf) and len(lemma) - len(suf) >= 4:
            stem = lemma[: -len(suf)]
            rz = zipf_frequency(stem, "en")
            if rz > best_root_z:
                best_root_z = rz
    for pre in PREFIX_RULES:
        if lemma.startswith(pre) and len(lemma) - len(pre) >= 4:
            stem = lemma[len(pre) :]
            rz = zipf_frequency(stem, "en")
            if rz > best_root_z:
                best_root_z = rz

    # If root is significantly more common (>= 4.6), boost effective familiarity
    if best_root_z >= 4.6 and best_root_z > base_z + 0.5:
        return round(min(best_root_z - 0.25, base_z + 0.65), 2)
    return round(base_z, 2)


def load_phrase_rules(conn: sqlite3.Connection) -> list[tuple[re.Pattern, str, str, Any]]:
    """Preload and compile multi-word phrase patterns once per page request."""
    rows = conn.execute(
        """
        SELECT de.lemma AS phrase, de.zh_short, uv.mastery, uv.custom_meaning
        FROM dictionary_entries de
        LEFT JOIN user_vocabulary uv ON uv.lemma = de.lemma
        WHERE de.lemma LIKE '% %'
        UNION
        SELECT uv.lemma AS phrase, COALESCE(uv.custom_meaning, de.zh_short, '') AS zh_short, uv.mastery, uv.custom_meaning
        FROM user_vocabulary uv
        LEFT JOIN dictionary_entries de ON de.lemma = uv.lemma
        WHERE uv.lemma LIKE '% %'
        """
    ).fetchall()

    rules: list[tuple[re.Pattern, str, str, Any]] = []
    for r in sorted(rows, key=lambda x: len(x["phrase"]), reverse=True):
        phrase = r["phrase"].strip()
        if not phrase:
            continue
        mastery = r["mastery"]
        if mastery is not None and mastery >= 3:
            continue
        zh = _clean_inline_gloss((r["custom_meaning"] or r["zh_short"] or "").strip(), max_len=6)
        rules.append((re.compile(r"\b" + re.escape(phrase) + r"\b", re.IGNORECASE), phrase, zh, mastery))
    return rules


def _match_phrases(
    text: str,
    conn: sqlite3.Connection,
    preloaded_rules: list[tuple[re.Pattern, str, str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[tuple[int, int]]]:
    rules = preloaded_rules if preloaded_rules is not None else load_phrase_rules(conn)
    lower_text = text.lower()
    found: list[dict[str, Any]] = []
    occupied: list[tuple[int, int]] = []
    seen_phrases: set[str] = set()

    for pattern, phrase, zh, mastery in rules:
        for m in pattern.finditer(lower_text):
            s, e = m.start(), m.end()
            if any(not (e <= os or s >= oe) for os, oe in occupied):
                continue
            occupied.append((s, e))
            if phrase in seen_phrases:
                continue
            seen_phrases.add(phrase)
            # Show inline ruby gloss for important phrases unless user is in Learning (retrieval) state
            disp = "underline" if mastery == 2 else ("ruby" if zh else "highlight")
            found.append(
                {
                    "start": s,
                    "end": e,
                    "surface": text[s:e],
                    "lemma": phrase,
                    "zipf": 3.0,
                    "cefr": "phrase",
                    "phonetic": "",
                    "mastery": mastery,
                    "display": disp,
                    "tier": "phrase",
                    "zh_short": zh,
                }
            )
    return found, occupied


def _load_semantic_from_cache(text: str, conn: sqlite3.Connection) -> Optional[dict[str, Any]]:
    norm = normalize_semantic_cache_text(text)
    if not norm:
        return None
    # Match any cached model for this exact paragraph text under task 'paragraph_semantic'
    row = conn.execute(
        "SELECT model FROM user_profile WHERE user_id = 'default'"
    ).fetchone() if False else None
    # Query most recent paragraph_semantic entry matching normalized text hash across models
    # First try exact active model keys, or fallback to scanning recent paragraph_semantic keys if needed
    rows = conn.execute(
        "SELECT cache_key, model, response_json FROM ai_cache WHERE task = 'paragraph_semantic' ORDER BY created_at DESC LIMIT 200"
    ).fetchall()
    for r in rows:
        expected = hashlib.sha256(f"paragraph_semantic::{r['model']}::{norm}".encode("utf-8")).hexdigest()
        if r["cache_key"] == expected:
            try:
                return json.loads(r["response_json"])
            except Exception:
                return None
    return None


def _split_sentence_spans(text: str) -> list[tuple[int, int, str]]:
    spans: list[tuple[int, int, str]] = []
    for m in SENTENCE_RE.finditer(text):
        seg = m.group(0)
        if seg.strip():
            spans.append((m.start(), m.end(), seg.strip()))
    return spans


def analyze_paragraph(
    text: str,
    vocab_size: int,
    annotation_density: float,
    reading_mode: str,
    conn: sqlite3.Connection,
    preloaded_phrases: list[tuple[re.Pattern, str, str, Any]] | None = None,
    vocab_offset: int = 0,
    semantic_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    matches = list(WORD_RE.finditer(text))
    if not matches:
        return {"annotations": [], "sentence_hints": [], "word_count": 0}

    effective_vocab = max(500, min(30000, vocab_size + vocab_offset))
    threshold_zipf = vocab_size_to_zipf_threshold(effective_vocab)
    if reading_mode == "intensive":
        effective_density = min(0.16, max(annotation_density, 0.10))
        effective_threshold = threshold_zipf + 0.15
    elif reading_mode == "original":
        effective_density = 0.0
        effective_threshold = 0.0
    else:
        vocab_boost = max(0.0, (5000 - min(5000, effective_vocab)) / 60000)
        effective_density = min(0.14, annotation_density + vocab_boost)
        effective_threshold = threshold_zipf

    sem = semantic_data if semantic_data is not None else (_load_semantic_from_cache(text, conn) if reading_mode != "original" else None)
    sem_units_by_lemma: dict[str, dict[str, Any]] = {}
    sem_idioms: list[dict[str, Any]] = []
    if sem and isinstance(sem.get("units"), list):
        for u in sem["units"]:
            if not isinstance(u, dict):
                continue
            u_lemma = str(u.get("lemma") or u.get("text") or "").lower().strip()
            u_text = str(u.get("text") or "").lower().strip()
            if not u_lemma and not u_text:
                continue
            if " " in u_text or " " in u_lemma or u.get("type") == "idiom":
                sem_idioms.append(u)
            if u_lemma:
                sem_units_by_lemma[u_lemma] = u
            if u_text and u_text not in sem_units_by_lemma:
                sem_units_by_lemma[u_text] = u

    raw_phrase_anns, phrase_ranges = (
        _match_phrases(text, conn, preloaded_phrases) if reading_mode != "original" else ([], [])
    )

    def _phrase_min_zipf(phrase_str: str) -> float:
        zs = [
            zipf_frequency(lemmatize_en(w) or w.lower(), "en")
            for w in WORD_RE.findall(phrase_str)
            if w.lower() not in STOP_WORDS and len(w) > 2
        ]
        return min(zs) if zs else 5.0

    # Filter dictionary phrases by user's effective vocabulary threshold so easy phrases fade out at C1/C2
    phrase_anns: list[dict[str, Any]] = []
    filtered_ranges: list[tuple[int, int]] = []
    for pa in raw_phrase_anns:
        words_in_p = pa["surface"].split()
        if len(words_in_p) > 4:
            continue
        p_zipf = _phrase_min_zipf(pa["surface"])
        if pa["mastery"] is None and p_zipf >= effective_threshold + 0.35:
            continue
        phrase_anns.append(pa)
        filtered_ranges.append((pa["start"], pa["end"]))
    phrase_ranges = filtered_ranges

    # Inject LLM-detected contextual idioms / multi-word terms not already matched by dictionary
    if reading_mode != "original" and sem_idioms:
        lower_text = text.lower()
        for u in sem_idioms:
            p_text = str(u.get("text") or u.get("lemma") or "").strip()
            if not p_text or " " not in p_text:
                continue
            if len(p_text.split()) > 4:
                continue
            imp = int(u.get("importance", 2) or 2)
            risk = int(u.get("misunderstanding_risk", 2) or 2)
            p_zipf = _phrase_min_zipf(p_text)
            # Skip easy transparent phrases unless high misunderstanding risk
            if risk < 3 and p_zipf >= effective_threshold + 0.35:
                continue
            pat = re.compile(r"\b" + re.escape(p_text) + r"\b", re.IGNORECASE)
            for m in pat.finditer(lower_text):
                s, e = m.start(), m.end()
                if any(not (e <= ps or s >= pe) for ps, pe in phrase_ranges):
                    continue
                phrase_ranges.append((s, e))
                gloss = _clean_inline_gloss(str(u.get("gloss") or "").strip(), max_len=6)
                if gloss and (imp >= 2 or risk >= 2):
                    phrase_anns.append(
                        {
                            "start": s,
                            "end": e,
                            "surface": text[s:e],
                            "lemma": str(u.get("lemma") or p_text).lower(),
                            "zipf": p_zipf,
                            "cefr": "phrase",
                            "phonetic": "",
                            "mastery": None,
                            "display": "ruby",
                            # Only true idioms / high-risk polysemy traps get purple highlight; regular collocations blend in amber
                            "tier": "phrase" if risk >= 3 else "hard",
                            "zh_short": gloss,
                        }
                    )
                break

    candidates = []
    lemmas_needed = set()

    for m in matches:
        s, e = m.start(), m.end()
        if any(not (e <= ps or s >= pe) for ps, pe in phrase_ranges):
            continue
        surface = m.group(0)
        if len(surface) <= 2:
            continue
        lemma = lemmatize_en(surface)
        if not lemma or lemma in STOP_WORDS:
            continue
        lemmas_needed.add(lemma)
        candidates.append((s, e, surface, lemma))

    if not candidates and not phrase_anns:
        return {"annotations": [], "sentence_hints": [], "word_count": len(matches)}

    user_vocab: dict[str, dict] = {}
    dict_map: dict[str, dict] = {}
    if lemmas_needed:
        placeholders = ",".join("?" for _ in lemmas_needed)
        user_rows = conn.execute(
            f"SELECT lemma, mastery, lookup_count, custom_meaning FROM user_vocabulary WHERE lemma IN ({placeholders})",
            list(lemmas_needed),
        ).fetchall()
        user_vocab = {r["lemma"]: dict(r) for r in user_rows}
        dict_map = batch_lookup_words(list(lemmas_needed), conn)

    scored = []
    for start, end, surface, lemma in candidates:
        uv = user_vocab.get(lemma)
        mastery = uv["mastery"] if uv else None
        eff_zipf = _effective_zipf(surface, lemma)

        dict_entry = dict_map.get(lemma)
        sem_unit = sem_units_by_lemma.get(lemma) or sem_units_by_lemma.get(surface.lower())
        sem_gloss = str(sem_unit.get("gloss", "")).strip() if sem_unit else ""
        raw_zh = (
            (uv.get("custom_meaning") if uv else "")
            or sem_gloss
            or (dict_entry["zh_short"] if dict_entry else "")
        )
        zh_short = _clean_inline_gloss(raw_zh, max_len=6)
        cefr = dict_entry["cefr"] if dict_entry else ""
        phonetic = dict_entry["phonetic"] if dict_entry else ""

        importance = int(sem_unit.get("importance", 2) or 2) if sem_unit else 2
        guessability = int(sem_unit.get("guessability", 1) or 1) if sem_unit else 1
        mis_risk = int(sem_unit.get("misunderstanding_risk", 1) or 1) if sem_unit else 1

        display = "none"
        tier = "normal"
        priority = 0.0

        if mastery is not None:
            if mastery >= 3:
                display = "none"
            elif mastery == 2:
                display = "underline"
                tier = "learning"
                priority = 1.5
            elif mastery == 0:
                display = "ruby"
                tier = "hard"
                priority = 3.0 + max(0.0, 5.0 - eff_zipf)
            else:
                display = "highlight"
                tier = "medium"
                priority = 1.8
        elif reading_mode != "original":
            is_all_caps = surface.isupper() and len(surface) > 1
            is_title_case = surface[0].isupper() and start > 0 and text[start - 1] not in ".!?\n"
            if is_all_caps or (eff_zipf == 0.0 and is_title_case):
                display = "none"
            elif mis_risk >= 3 and sem_gloss:
                # Implicit obstacle / polysemy trap: bypass Zipf threshold
                display = "ruby"
                tier = "hard"
                base_obstacle = max(1.15, effective_threshold - eff_zipf + 0.8)
                priority = base_obstacle * (0.65 + 0.30 * importance) - 0.35 * (guessability - 1)
            elif sem_unit and importance == 1 and guessability >= 2:
                # Low importance & guessable in context -> suppress noise
                display = "none"
            elif eff_zipf < effective_threshold - 0.70:
                display = "ruby"
                tier = "hard"
                base_obstacle = effective_threshold - eff_zipf
                priority = base_obstacle * (0.65 + 0.30 * importance) - 0.35 * (guessability - 1)
            elif eff_zipf < effective_threshold:
                if sem and not sem_unit and reading_mode == "adaptive":
                    # When semantic analysis is available, skip unflagged borderline words to boost Precision
                    display = "none"
                else:
                    display = "ruby" if reading_mode == "intensive" else "highlight"
                    tier = "medium"
                    base_obstacle = effective_threshold - eff_zipf
                    priority = base_obstacle * (0.65 + 0.30 * importance) - 0.35 * (guessability - 1)

        scored.append(
            {
                "start": start,
                "end": end,
                "surface": surface,
                "lemma": lemma,
                "zipf": eff_zipf,
                "cefr": cefr,
                "phonetic": phonetic,
                "mastery": mastery,
                "display": display,
                "tier": tier,
                "zh_short": zh_short,
                "priority": priority,
            }
        )

    # Strict Attention Budget: scale smoothly with user's effective_density so "提示太多 / 有点吃力" produces immediate visible changes
    ruby_cap_ratio = min(0.09, effective_density * 0.95) if sem else min(0.06, effective_density * 0.75)
    max_ruby = max(1, math.ceil(len(matches) * ruby_cap_ratio)) if effective_density > 0 else 0
    if sem and effective_density > 0 and len(matches) < 45:
        if effective_density <= 0.055:
            max_ruby = min(max_ruby, 1)
        elif effective_density >= 0.11:
            max_ruby = max(max_ruby, 4)
        else:
            max_ruby = max(max_ruby, 2)
    max_cue = max(1, math.ceil(len(matches) * min(0.06, effective_density * 0.75))) if effective_density > 0 else 0

    explicit_items = [item for item in scored if item["display"] != "none" and item["mastery"] is not None]
    auto_ruby = [item for item in scored if item["display"] == "ruby" and item["mastery"] is None]
    auto_cue = [item for item in scored if item["display"] == "highlight" and item["mastery"] is None]

    auto_ruby.sort(key=lambda x: x["priority"], reverse=True)
    auto_cue.sort(key=lambda x: x["priority"], reverse=True)

    seen_lemmas: set[str] = set()
    occupied_centers: list[int] = []
    selected_explicit = []
    for item in explicit_items:
        if item["lemma"] in seen_lemmas:
            continue
        seen_lemmas.add(item["lemma"])
        occupied_centers.append(item["start"])
        selected_explicit.append(item)

    def _too_close(pos: int, min_gap: int = 12) -> bool:
        return any(abs(pos - c) < min_gap for c in occupied_centers)

    selected_ruby = []
    for item in auto_ruby:
        if len(selected_ruby) >= max_ruby:
            break
        if item["lemma"] in seen_lemmas:
            continue
        is_very_hard = item["zipf"] > 0 and item["zipf"] < effective_threshold - 0.9
        if not is_very_hard and _too_close(item["start"], min_gap=12):
            continue
        seen_lemmas.add(item["lemma"])
        occupied_centers.append(item["start"])
        selected_ruby.append(item)

    selected_cue = []
    for item in auto_cue:
        if len(selected_cue) >= max_cue:
            break
        if item["lemma"] in seen_lemmas:
            continue
        seen_lemmas.add(item["lemma"])
        selected_cue.append(item)

    # Granularity Escalation (G1 -> G2/G3): if a long/complex sentence has >= 3 ruby items,
    # suppress excess inline glosses and surface sentence-level chunk/backbone hint instead.
    sentence_hints: list[dict[str, Any]] = []
    if reading_mode != "original":
        sem_sentences = sem.get("sentences", []) if sem and isinstance(sem.get("sentences"), list) else []
        for s_start, s_end, s_text in _split_sentence_spans(text):
            in_sent_ruby = [
                it for it in selected_ruby if s_start <= it["start"] < s_end
            ]
            matched_sem_sent = None
            s_norm = re.sub(r"[^a-z0-9 ]+", "", s_text.lower())
            s_words = set(s_norm.split())
            best_overlap = 0.0
            for ss in sem_sentences:
                if not isinstance(ss, dict):
                    continue
                ss_txt = str(ss.get("text") or "").strip()
                ss_norm = re.sub(r"[^a-z0-9 ]+", "", ss_txt.lower())
                if not ss_norm:
                    continue
                if ss_norm[:30] in s_norm or s_norm[:30] in ss_norm:
                    matched_sem_sent = ss
                    break
                ss_words = set(ss_norm.split())
                if s_words and ss_words:
                    overlap = len(s_words & ss_words) / max(1, min(len(s_words), len(ss_words)))
                    if overlap > 0.55 and overlap > best_overlap:
                        best_overlap = overlap
                        matched_sem_sent = ss

            has_useful_hint = bool(
                matched_sem_sent
                and (matched_sem_sent.get("backbone") or matched_sem_sent.get("chunks"))
            )

            sent_words = len(WORD_RE.findall(s_text))
            if len(in_sent_ruby) >= 3 and has_useful_hint:
                # Keep top-1 highest priority ruby, downgrade the rest to highlight
                in_sent_ruby.sort(key=lambda x: x["priority"], reverse=True)
                downgraded = 0
                for extra in in_sent_ruby[1:]:
                    extra["display"] = "highlight"
                    downgraded += 1
                sentence_hints.append(
                    {
                        "start": s_start,
                        "end": s_end,
                        "text": s_text,
                        "complexity": int(matched_sem_sent.get("complexity", 3) or 3),
                        "chunks": matched_sem_sent.get("chunks", []),
                        "backbone": matched_sem_sent.get("backbone", ""),
                        "downgraded_count": downgraded,
                    }
                )
            elif has_useful_hint and (
                int(matched_sem_sent.get("complexity", 1) or 1) >= 2 or sent_words >= 20
            ):
                sentence_hints.append(
                    {
                        "start": s_start,
                        "end": s_end,
                        "text": s_text,
                        "complexity": int(matched_sem_sent.get("complexity", 2) or 2),
                        "chunks": matched_sem_sent.get("chunks", []),
                        "backbone": matched_sem_sent.get("backbone", ""),
                        "downgraded_count": 0,
                    }
                )

    final_annotations = phrase_anns + selected_explicit + selected_ruby + selected_cue
    final_annotations.sort(key=lambda x: x["start"])

    for item in final_annotations:
        item.pop("priority", None)

    return {
        "annotations": final_annotations,
        "sentence_hints": sentence_hints,
        "word_count": len(matches),
    }
