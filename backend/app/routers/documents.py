from pathlib import Path
from typing import Optional
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel

from ..config import DATA_DIR
from ..database import get_db
from ..services.nlp import analyze_paragraph, load_phrase_rules
from ..services.parser import _split_paragraphs_with_headings, parse_epub_bytes, parse_pdf_bytes, parse_txt_bytes, parse_url

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


class TextImportRequest(BaseModel):
    title: str
    text: str
    domain: str = "general"


class UrlImportRequest(BaseModel):
    url: str
    domain: str = "general"


class ProgressUpdate(BaseModel):
    last_paragraph_index: int


def _save_document(
    title: str,
    source_type: str,
    source_ref: str,
    domain: str,
    paragraphs: list[tuple[str, str]],
) -> dict:
    if not paragraphs:
        raise HTTPException(status_code=400, detail="No readable paragraphs found in document.")

    total_words = sum(len(p[1].split()) for p in paragraphs)
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO documents (title, source_type, source_ref, domain, total_words)
            VALUES (?, ?, ?, ?, ?)
            """,
            (title.strip() or "Untitled", source_type, source_ref, domain, total_words),
        )
        doc_id = cur.lastrowid
        conn.executemany(
            """
            INSERT INTO paragraphs (document_id, paragraph_index, chapter_title, text, word_count)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (doc_id, idx, chapter, text, len(text.split()))
                for idx, (chapter, text) in enumerate(paragraphs)
            ],
        )
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row)


@router.get("")
def list_documents():
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT d.*, COUNT(p.id) AS paragraph_count
            FROM documents d
            LEFT JOIN paragraphs p ON p.document_id = d.id
            GROUP BY d.id
            ORDER BY d.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/import-text")
def import_text(payload: TextImportRequest):
    paras = _split_paragraphs_with_headings(payload.text)
    return _save_document(payload.title, "txt", "", payload.domain, paras)


@router.post("/import-url")
def import_url(payload: UrlImportRequest):
    try:
        title, paras = parse_url(payload.url)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return _save_document(title, "url", payload.url, payload.domain, paras)


@router.post("/import-file")
async def import_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    domain: str = Form("general"),
):
    filename = file.filename or "document.txt"
    ext = Path(filename).suffix.lower()
    data = await file.read()
    doc_title = title or Path(filename).stem

    if ext in (".txt", ".md"):
        paras = parse_txt_bytes(data)
        source_type = "txt"
    elif ext == ".pdf":
        paras = parse_pdf_bytes(data)
        source_type = "pdf"
    elif ext == ".epub":
        tmp_dir = DATA_DIR / "tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = tmp_dir / f"{uuid.uuid4().hex}.epub"
        paras = parse_epub_bytes(data, tmp_path)
        source_type = "epub"
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported file format: {ext}. Supported: .txt, .md, .pdf, .epub")

    return _save_document(doc_title, source_type, filename, domain, paras)


@router.get("/{doc_id}")
def get_document_reader(
    doc_id: int,
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
):
    with get_db() as conn:
        doc = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        profile = conn.execute("SELECT * FROM user_profile WHERE user_id = 'default'").fetchone()
        vocab_size = profile["vocab_size"]
        vocab_offset = profile["vocab_offset"] if "vocab_offset" in profile.keys() else 0
        density = profile["annotation_density"]
        mode = profile["reading_mode"]

        total_paras = conn.execute(
            "SELECT COUNT(*) AS cnt FROM paragraphs WHERE document_id = ?", (doc_id,)
        ).fetchone()["cnt"]

        rows = conn.execute(
            """
            SELECT id, paragraph_index, chapter_title, text, word_count
            FROM paragraphs
            WHERE document_id = ?
            ORDER BY paragraph_index ASC
            LIMIT ? OFFSET ?
            """,
            (doc_id, limit, offset),
        ).fetchall()

        phrase_rules = load_phrase_rules(conn) if mode != "original" else []
        enriched = []
        for r in rows:
            analysis = analyze_paragraph(
                r["text"], vocab_size, density, mode, conn, phrase_rules, vocab_offset=vocab_offset
            )
            enriched.append(
                {
                    "id": r["id"],
                    "paragraph_index": r["paragraph_index"],
                    "chapter_title": r["chapter_title"],
                    "text": r["text"],
                    "word_count": analysis["word_count"],
                    "annotations": analysis["annotations"],
                    "sentence_hints": analysis.get("sentence_hints", []),
                }
            )

        return {
            "document": dict(doc),
            "total_paragraphs": total_paras,
            "offset": offset,
            "limit": limit,
            "paragraphs": enriched,
        }


@router.get("/{doc_id}/toc")
def get_document_toc(doc_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT chapter_title, MIN(paragraph_index) AS start_index, COUNT(*) AS paragraph_count
            FROM paragraphs
            WHERE document_id = ? AND chapter_title != ''
            GROUP BY chapter_title
            ORDER BY start_index ASC
            """,
            (doc_id,),
        ).fetchall()
        return [dict(r) for r in rows]


@router.patch("/{doc_id}/progress")
def update_progress(doc_id: int, payload: ProgressUpdate):
    with get_db() as conn:
        conn.execute(
            "UPDATE documents SET last_paragraph_index = ? WHERE id = ?",
            (payload.last_paragraph_index, doc_id),
        )
    return {"ok": True}


@router.delete("/{doc_id}")
def delete_document(doc_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    return {"ok": True}
