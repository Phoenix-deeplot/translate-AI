import csv
import io
import json
from typing import Literal, Optional

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from wordfreq import zipf_frequency

from ..database import get_db
from ..services.dictionary import lookup_word
from ..services.nlp import lemmatize_en

router = APIRouter(prefix="/api/v1/vocabulary", tags=["vocabulary"])


class VocabUpdate(BaseModel):
    mastery: int = Field(..., ge=0, le=4)
    custom_meaning: Optional[str] = None
    note: Optional[str] = None
    example_sentence: Optional[str] = None


class DictEntryCreate(BaseModel):
    word: str
    zh_short: str
    zh_detail: str = ""
    phonetic: str = ""
    cefr: str = ""
    add_to_learning: bool = True


@router.get("")
def list_vocabulary(
    mastery: Optional[int] = Query(None, ge=0, le=4),
    q: Optional[str] = Query(None),
):
    with get_db() as conn:
        sql = """
            SELECT uv.*, de.phonetic, de.zh_short, de.zh_detail, de.cefr
            FROM user_vocabulary uv
            LEFT JOIN dictionary_entries de ON de.lemma = uv.lemma
            WHERE 1=1
        """
        params: list = []
        if mastery is not None:
            sql += " AND uv.mastery = ?"
            params.append(mastery)
        if q and q.strip():
            sql += " AND (uv.lemma LIKE ? OR uv.custom_meaning LIKE ? OR de.zh_short LIKE ?)"
            like = f"%{q.strip().lower()}%"
            params.extend([like, like, like])
        sql += " ORDER BY uv.updated_at DESC"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


@router.get("/stats")
def get_learning_stats():
    with get_db() as conn:
        doc_stats = conn.execute(
            "SELECT COUNT(*) AS doc_count, COALESCE(SUM(total_words), 0) AS total_words FROM documents"
        ).fetchone()
        vocab_rows = conn.execute(
            "SELECT mastery, COUNT(*) AS cnt FROM user_vocabulary GROUP BY mastery"
        ).fetchall()
        dict_count = conn.execute("SELECT COUNT(*) AS cnt FROM dictionary_entries").fetchone()["cnt"]
        cache_count = conn.execute("SELECT COUNT(*) AS cnt FROM ai_cache").fetchone()["cnt"]
        total_lookups = conn.execute(
            "SELECT COALESCE(SUM(lookup_count), 0) AS cnt FROM user_vocabulary"
        ).fetchone()["cnt"]

        breakdown = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
        for r in vocab_rows:
            breakdown[r["mastery"]] = r["cnt"]

        return {
            "documents_count": doc_stats["doc_count"],
            "library_total_words": doc_stats["total_words"],
            "vocabulary_total": sum(breakdown.values()),
            "mastery_breakdown": breakdown,
            "dictionary_entries_count": dict_count,
            "ai_cache_count": cache_count,
            "total_lookups": total_lookups,
        }


@router.get("/review")
def get_review_queue(limit: int = Query(15, ge=1, le=50)):
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT uv.*, de.phonetic, de.zh_short, de.zh_detail, de.cefr
            FROM user_vocabulary uv
            LEFT JOIN dictionary_entries de ON de.lemma = uv.lemma
            WHERE uv.mastery IN (0, 1, 2)
            ORDER BY uv.lookup_count DESC, uv.updated_at ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


@router.get("/export")
def export_vocabulary(format: Literal["md", "csv"] = Query("md")):
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT uv.lemma, uv.mastery, uv.lookup_count, uv.custom_meaning, uv.note, uv.example_sentence,
                   de.phonetic, de.zh_short, de.cefr
            FROM user_vocabulary uv
            LEFT JOIN dictionary_entries de ON de.lemma = uv.lemma
            ORDER BY uv.mastery ASC, uv.updated_at DESC
            """
        ).fetchall()

    mastery_names = {0: "Unknown", 1: "Recognized", 2: "Learning", 3: "Familiar", 4: "Mastered"}

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Word/Phrase", "Phonetic", "Meaning", "CEFR", "Mastery", "Lookups", "Example", "Note"])
        for r in rows:
            meaning = r["custom_meaning"] or r["zh_short"] or ""
            writer.writerow([
                r["lemma"],
                r["phonetic"] or "",
                meaning,
                r["cefr"] or "",
                mastery_names.get(r["mastery"], ""),
                r["lookup_count"],
                r["example_sentence"] or "",
                r["note"] or "",
            ])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=vocabulary_export.csv"},
        )

    lines = ["# Personal Vocabulary & Phrases\n"]
    for r in rows:
        meaning = r["custom_meaning"] or r["zh_short"] or "(未填写)"
        phon = f" `{r['phonetic']}`" if r["phonetic"] else ""
        cefr = f" [{r['cefr']}]" if r["cefr"] else ""
        lines.append(f"## {r['lemma']}{phon}{cefr} — **{meaning}**")
        lines.append(f"- 状态: {mastery_names.get(r['mastery'], '')} | 查词次数: {r['lookup_count']}")
        if r["example_sentence"]:
            lines.append(f"- 原句: > {r['example_sentence']}")
        if r["note"]:
            lines.append(f"- 笔记: {r['note']}")
        lines.append("")

    return Response(
        content="\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=vocabulary_export.md"},
    )


@router.post("/dictionary/entry")
def add_dictionary_entry(payload: DictEntryCreate):
    raw = payload.word.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Word or phrase cannot be empty")
    key = raw.lower() if " " in raw else (lemmatize_en(raw) or raw.lower())
    with get_db() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO dictionary_entries (lemma, phonetic, pos, zh_short, zh_detail, cefr, source)
            VALUES (?, ?, '', ?, ?, ?, 'manual')
            """,
            (key, payload.phonetic.strip(), payload.zh_short.strip(), payload.zh_detail.strip(), payload.cefr.strip()),
        )
        if payload.add_to_learning:
            conn.execute(
                """
                INSERT INTO user_vocabulary (lemma, mastery, lookup_count, custom_meaning)
                VALUES (?, 2, 1, ?)
                ON CONFLICT(lemma) DO UPDATE SET
                    custom_meaning = COALESCE(NULLIF(excluded.custom_meaning, ''), user_vocabulary.custom_meaning),
                    updated_at = datetime('now')
                """,
                (key, payload.zh_short.strip()),
            )
    return {"ok": True, "lemma": key}


@router.post("/dictionary/import")
async def import_dictionary_file(file: UploadFile = File(...)):
    filename = (file.filename or "").lower()
    raw_bytes = await file.read()
    text = raw_bytes.decode("utf-8", errors="replace")

    entries: list[tuple[str, str, str, str]] = []
    if filename.endswith(".json"):
        data = json.loads(text)
        if isinstance(data, dict):
            for k, v in data.items():
                zh = v if isinstance(v, str) else (v.get("zh_short") or v.get("translation") or "")
                if k and zh:
                    entries.append((k.strip().lower(), "", str(zh).strip()[:120], ""))
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    w = item.get("word") or item.get("lemma") or ""
                    zh = item.get("zh_short") or item.get("translation") or item.get("meaning") or ""
                    if w and zh:
                        entries.append((w.strip().lower(), str(item.get("phonetic", "")), str(zh).strip()[:120], ""))
    elif filename.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            w = row.get("word") or row.get("lemma") or row.get("Word") or ""
            zh = row.get("translation") or row.get("zh_short") or row.get("meaning") or row.get("Translation") or ""
            phon = row.get("phonetic") or ""
            if w and zh:
                # Keep concise first meaning if ECDICT multi-line
                short_zh = str(zh).replace("\\n", "; ").split(";")[0].strip()[:80]
                entries.append((w.strip().lower(), phon.strip(), short_zh, ""))
    else:
        raise HTTPException(status_code=400, detail="请上传 .csv 或 .json 格式词库文件")

    if not entries:
        raise HTTPException(status_code=400, detail="未解析到有效词条（需要 word 与 translation/zh_short 字段）")

    with get_db() as conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO dictionary_entries (lemma, phonetic, pos, zh_short, zh_detail, cefr, source)
            VALUES (?, ?, '', ?, '', ?, 'imported')
            """,
            entries,
        )
    return {"ok": True, "imported_count": len(entries)}


@router.get("/lookup/{word}")
def lookup_word_detail(word: str):
    raw = word.strip()
    lemma = raw.lower() if " " in raw else (lemmatize_en(raw) or raw.lower())
    zipf = round(zipf_frequency(lemma, "en"), 2)

    with get_db() as conn:
        dict_entry = lookup_word(lemma, conn)
        uv = conn.execute("SELECT * FROM user_vocabulary WHERE lemma = ?", (lemma,)).fetchone()

        if uv:
            conn.execute(
                "UPDATE user_vocabulary SET lookup_count = lookup_count + 1, updated_at = datetime('now') WHERE lemma = ?",
                (lemma,),
            )
            mastery = uv["mastery"]
            lookup_count = uv["lookup_count"] + 1
            custom_meaning = uv["custom_meaning"]
            note = uv["note"]
        else:
            conn.execute(
                """
                INSERT INTO user_vocabulary (lemma, mastery, lookup_count)
                VALUES (?, 2, 1)
                """,
                (lemma,),
            )
            mastery = 2
            lookup_count = 1
            custom_meaning = ""
            note = ""

        return {
            "surface": word,
            "lemma": lemma,
            "zipf": zipf,
            "phonetic": dict_entry["phonetic"] if dict_entry else "",
            "pos": dict_entry["pos"] if dict_entry else "",
            "zh_short": dict_entry["zh_short"] if dict_entry else "",
            "zh_detail": dict_entry["zh_detail"] if dict_entry else "",
            "cefr": dict_entry["cefr"] if dict_entry else "",
            "mastery": mastery,
            "lookup_count": lookup_count,
            "custom_meaning": custom_meaning,
            "note": note,
        }


@router.put("/{word}")
def upsert_vocabulary(word: str, payload: VocabUpdate):
    raw = word.strip()
    lemma = raw.lower() if " " in raw else (lemmatize_en(raw) or raw.lower())
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM user_vocabulary WHERE lemma = ?", (lemma,)).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE user_vocabulary
                SET mastery = ?,
                    custom_meaning = COALESCE(?, custom_meaning),
                    note = COALESCE(?, note),
                    example_sentence = COALESCE(?, example_sentence),
                    updated_at = datetime('now')
                WHERE lemma = ?
                """,
                (
                    payload.mastery,
                    payload.custom_meaning,
                    payload.note,
                    payload.example_sentence,
                    lemma,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO user_vocabulary (lemma, mastery, lookup_count, custom_meaning, note, example_sentence)
                VALUES (?, ?, 1, ?, ?, ?)
                """,
                (
                    lemma,
                    payload.mastery,
                    payload.custom_meaning or "",
                    payload.note or "",
                    payload.example_sentence or "",
                ),
            )
        row = conn.execute("SELECT * FROM user_vocabulary WHERE lemma = ?", (lemma,)).fetchone()
        return dict(row)
