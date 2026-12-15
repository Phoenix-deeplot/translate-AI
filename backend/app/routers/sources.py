import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Literal, Optional
import uuid

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from ..config import DATA_DIR
from ..database import get_db
from ..routers.documents import _save_document
from ..services.parser import parse_epub_bytes, parse_pdf_bytes, parse_txt_bytes, parse_url

router = APIRouter(prefix="/api/v1/sources", tags=["sources"])

DEFAULT_SOURCES = [
    ("arXiv · 经济学 (Economics)", "economics", "arxiv", "cat:econ.GN OR cat:econ.EM"),
    ("arXiv · 金融 (Quant Finance)", "finance", "arxiv", "cat:q-fin.EC OR cat:q-fin.GN"),
    ("arXiv · 人工智能 (AI & Tech)", "technology", "arxiv", "cat:cs.AI OR cat:cs.CL"),
    ("Project Gutenberg · 英文原版书", "books", "gutendex", "political economy"),
    ("MIT Technology Review", "technology", "rss", "https://www.technologyreview.com/feed/"),
    ("Brookings · 政策与治理", "political_economy", "rss", "https://www.brookings.edu/feed/"),
]


def seed_default_sources() -> None:
    with get_db() as conn:
        cnt = conn.execute("SELECT COUNT(*) AS c FROM content_sources").fetchone()["c"]
        if cnt == 0:
            conn.executemany(
                """
                INSERT INTO content_sources (name, category, source_type, url_or_query)
                VALUES (?, ?, ?, ?)
                """,
                DEFAULT_SOURCES,
            )


class SourceCreate(BaseModel):
    name: str
    category: str = "general"
    source_type: Literal["rss", "arxiv", "gutendex"] = "rss"
    url_or_query: str


class RemoteImportRequest(BaseModel):
    title: str
    url: str
    format: Literal["url", "pdf", "epub", "txt"] = "url"
    domain: str = "general"


@router.get("")
def list_sources():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM content_sources WHERE enabled = 1 ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


@router.post("")
def create_source(payload: SourceCreate):
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO content_sources (name, category, source_type, url_or_query)
            VALUES (?, ?, ?, ?)
            """,
            (payload.name, payload.category, payload.source_type, payload.url_or_query),
        )
        row = conn.execute("SELECT * FROM content_sources WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.delete("/{source_id}")
def delete_source(source_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM content_sources WHERE id = ?", (source_id,))
    return {"ok": True}


@router.get("/arxiv")
async def search_arxiv(query: str = Query("cat:econ.GN"), max_results: int = Query(10, ge=1, le=25)):
    url = "https://export.arxiv.org/api/query"
    params = {
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"arXiv 请求失败: {exc}")

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(resp.text)
    items = []
    for entry in root.findall("atom:entry", ns):
        title = (entry.findtext("atom:title", "", ns) or "").strip().replace("\n", " ")
        summary = (entry.findtext("atom:summary", "", ns) or "").strip().replace("\n", " ")
        published = (entry.findtext("atom:published", "", ns) or "")[:10]
        abs_url = entry.findtext("atom:id", "", ns) or ""
        pdf_url = ""
        for link in entry.findall("atom:link", ns):
            if link.attrib.get("title") == "pdf":
                pdf_url = link.attrib.get("href", "")
        if not pdf_url and "/abs/" in abs_url:
            pdf_url = abs_url.replace("/abs/", "/pdf/") + ".pdf"
        authors = [
            a.findtext("atom:name", "", ns)
            for a in entry.findall("atom:author", ns)
        ]
        items.append(
            {
                "title": title,
                "summary": summary[:320] + ("..." if len(summary) > 320 else ""),
                "published": published,
                "authors": ", ".join(authors[:3]),
                "pdf_url": pdf_url,
                "abs_url": abs_url,
            }
        )
    return items


@router.get("/books")
async def search_gutenberg(query: str = Query("economics")):
    url = "https://gutendex.com/books"
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get(url, params={"search": query, "languages": "en"})
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gutendex 书库请求失败: {exc}")

    books = []
    for item in data.get("results", [])[:15]:
        formats = item.get("formats", {})
        epub_url = formats.get("application/epub+zip") or ""
        txt_url = formats.get("text/plain; charset=utf-8") or formats.get("text/plain; charset=us-ascii") or ""
        if not epub_url and not txt_url:
            continue
        authors = [a.get("name", "") for a in item.get("authors", [])]
        books.append(
            {
                "id": item.get("id"),
                "title": item.get("title", "Untitled"),
                "authors": ", ".join(authors[:2]),
                "subjects": item.get("subjects", [])[:3],
                "epub_url": epub_url,
                "txt_url": txt_url,
                "download_count": item.get("download_count", 0),
            }
        )
    return books


@router.get("/{source_id}/rss")
async def fetch_rss_feed(source_id: int):
    with get_db() as conn:
        src = conn.execute("SELECT * FROM content_sources WHERE id = ?", (source_id,)).fetchone()
        if not src:
            raise HTTPException(status_code=404, detail="Source not found")
        feed_url = src["url_or_query"]

    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get(feed_url, headers={"User-Agent": "PersonalReadingEngine/0.1"})
            resp.raise_for_status()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"RSS 获取失败: {exc}")

    root = ET.fromstring(resp.text)
    items = []

    # Support RSS 2.0 (<channel>/<item>) and Atom (<entry>)
    rss_items = root.findall(".//item")
    if rss_items:
        for it in rss_items[:15]:
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            desc = (it.findtext("description") or "").strip()
            pub = (it.findtext("pubDate") or "")[:16]
            items.append({"title": title, "link": link, "summary": desc[:260], "published": pub})
    else:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//atom:entry", ns)[:15]:
            title = (entry.findtext("atom:title", "", ns) or "").strip()
            link_el = entry.find("atom:link", ns)
            link = link_el.attrib.get("href", "") if link_el is not None else ""
            summary = (entry.findtext("atom:summary", "", ns) or "").strip()
            pub = (entry.findtext("atom:updated", "", ns) or "")[:10]
            items.append({"title": title, "link": link, "summary": summary[:260], "published": pub})

    return items


@router.post("/import-remote")
async def import_remote_content(payload: RemoteImportRequest):
    if payload.format == "url":
        try:
            title, paras = parse_url(payload.url)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return _save_document(payload.title or title, "url", payload.url, payload.domain, paras)

    try:
        async with httpx.AsyncClient(timeout=45, follow_redirects=True) as client:
            resp = await client.get(payload.url, headers={"User-Agent": "PersonalReadingEngine/0.1"})
            resp.raise_for_status()
            data = resp.content
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"远程文件下载失败: {exc}")

    if payload.format == "pdf":
        paras = parse_pdf_bytes(data)
        return _save_document(payload.title, "pdf", payload.url, payload.domain, paras)
    elif payload.format == "epub":
        tmp_dir = DATA_DIR / "tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = tmp_dir / f"{uuid.uuid4().hex}.epub"
        paras = parse_epub_bytes(data, tmp_path)
        return _save_document(payload.title, "epub", payload.url, payload.domain, paras)
    else:
        paras = parse_txt_bytes(data)
        return _save_document(payload.title, "txt", payload.url, payload.domain, paras)
