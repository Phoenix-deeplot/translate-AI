import math
import re
import sqlite3
from typing import Any

import simplemma
from wordfreq import zipf_frequency

from .dictionary import batch_lookup_words

WORD_RE = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*")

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
        zh = (r["custom_meaning"] or r["zh_short"] or "").strip()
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


def analyze_paragraph(
    text: str,
    vocab_size: int,
    annotation_density: float,
    reading_mode: str,
    conn: sqlite3.Connection,
    preloaded_phrases: list[tuple[re.Pattern, str, str, Any]] | None = None,
) -> dict[str, Any]:
    matches = list(WORD_RE.finditer(text))
    if not matches:
        return {"annotations": [], "word_count": 0}

    threshold_zipf = vocab_size_to_zipf_threshold(vocab_size)
    if reading_mode == "intensive":
        effective_density = min(0.16, max(annotation_density, 0.10))
        effective_threshold = threshold_zipf + 0.15
    elif reading_mode == "original":
        effective_density = 0.0
        effective_threshold = 0.0
    else:
        vocab_boost = max(0.0, (5000 - min(5000, vocab_size)) / 60000)
        effective_density = min(0.14, annotation_density + vocab_boost)
        effective_threshold = threshold_zipf

    phrase_anns, phrase_ranges = (
        _match_phrases(text, conn, preloaded_phrases) if reading_mode != "original" else ([], [])
    )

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
        return {"annotations": [], "word_count": len(matches)}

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
        zh_short = (uv.get("custom_meaning") if uv else "") or (dict_entry["zh_short"] if dict_entry else "")
        cefr = dict_entry["cefr"] if dict_entry else ""
        phonetic = dict_entry["phonetic"] if dict_entry else ""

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
            elif eff_zipf < effective_threshold - 0.70:
                display = "ruby"
                tier = "hard"
                priority = effective_threshold - eff_zipf
            elif eff_zipf < effective_threshold:
                display = "ruby" if reading_mode == "intensive" else "highlight"
                tier = "medium"
                priority = effective_threshold - eff_zipf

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

    # Strict budget: keep 90%+ of text pure & untouched
    max_ruby = max(1, math.ceil(len(matches) * min(0.06, effective_density * 0.75))) if effective_density > 0 else 0
    max_cue = max(1, math.ceil(len(matches) * min(0.06, effective_density * 0.75))) if effective_density > 0 else 0

    explicit_items = [item for item in scored if item["display"] != "none" and item["mastery"] is not None]
    auto_ruby = [item for item in scored if item["display"] == "ruby" and item["mastery"] is None]
    auto_cue = [item for item in scored if item["display"] == "highlight" and item["mastery"] is None]

    auto_ruby.sort(key=lambda x: x["priority"], reverse=True)
    auto_cue.sort(key=lambda x: x["priority"], reverse=True)

    seen_lemmas: set[str] = set()
    selected_explicit = []
    for item in explicit_items:
        if item["lemma"] in seen_lemmas:
            continue
        seen_lemmas.add(item["lemma"])
        selected_explicit.append(item)

    selected_ruby = []
    for item in auto_ruby:
        if len(selected_ruby) >= max_ruby:
            break
        if item["lemma"] in seen_lemmas:
            continue
        seen_lemmas.add(item["lemma"])
        selected_ruby.append(item)

    selected_cue = []
    for item in auto_cue:
        if len(selected_cue) >= max_cue:
            break
        if item["lemma"] in seen_lemmas:
            continue
        seen_lemmas.add(item["lemma"])
        selected_cue.append(item)

    final_annotations = phrase_anns + selected_explicit + selected_ruby + selected_cue
    final_annotations.sort(key=lambda x: x["start"])

    for item in final_annotations:
        item.pop("priority", None)

    return {
        "annotations": final_annotations,
        "word_count": len(matches),
    }
