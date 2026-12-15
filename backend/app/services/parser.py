import re
from pathlib import Path
from typing import Tuple

import pymupdf
import trafilatura
from bs4 import BeautifulSoup
from ebooklib import ITEM_DOCUMENT, epub

HEADING_RE = re.compile(
    r"^(#{1,3}\s+.+|(?:Chapter|CHAPTER|Part|PART|Section|SECTION)\s+[0-9IVXLC]+.*|\d+(?:\.\d+)*\s+[A-Z][A-Za-z0-9\s,:-]{2,70})$"
)
PAGE_NUM_RE = re.compile(r"^\s*(?:Page\s*)?\d{1,4}(?:\s*/\s*\d{1,4})?\s*$", re.IGNORECASE)
SENTENCE_END_RE = re.compile(r'[.!?:;"”’\)\]]\s*$')


_HYPHEN_KEEP_PREFIXES = {
    "self", "well", "non", "pre", "post", "anti", "pro", "semi", "multi", "inter",
    "over", "under", "high", "low", "long", "short", "real", "full", "half", "mid",
    "cross", "counter", "re", "co", "ex", "sub", "super", "micro", "macro", "ill",
}


def _dehyphenate(text: str) -> str:
    """Rejoin soft hyphenated line-breaks and PDF mid-word hyphen+space splits (e.g., 'diffi- culty' -> 'difficulty')."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Fix ligatures & zero-width spaces common in PDFs
    text = (
        text.replace("\ufb01", "fi")
        .replace("\ufb02", "fl")
        .replace("\ufb00", "ff")
        .replace("\ufb03", "ffi")
        .replace("\ufb04", "ffl")
        .replace("\u00ad", "")  # soft hyphen
        .replace("\u200b", "")
        .replace("\u2010", "-")
        .replace("\u2011", "-")
    )
    text = re.sub(r"([A-Za-z]{2,})-\s*\n\s*([a-z]{2,})", r"\1\2", text)

    def _join_broken_space(m: re.Match) -> str:
        left, right = m.group(1), m.group(2)
        if left.lower() in _HYPHEN_KEEP_PREFIXES:
            return m.group(0)
        return f"{left}{right}"

    return re.sub(r"\b([A-Za-z]{2,})-\s+([a-z]{2,})\b", _join_broken_space, text)


def _clean_whitespace(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def _format_heading(line: str) -> str:
    cleaned = line.lstrip("#").strip()
    if cleaned.isupper() and len(cleaned) > 4:
        return cleaned.title()
    return cleaned


def _split_paragraphs_with_headings(raw_text: str) -> list[tuple[str, str]]:
    text = _dehyphenate(raw_text)
    blocks = re.split(r"\n\s*\n+", text)
    result: list[tuple[str, str]] = []
    current_chapter = ""

    for block in blocks:
        lines = [_clean_whitespace(ln) for ln in block.split("\n") if _clean_whitespace(ln)]
        if not lines:
            continue

        # Check if first line is a heading
        if len(lines) == 1 and (HEADING_RE.match(lines[0]) or (lines[0].isupper() and 4 <= len(lines[0]) <= 60)):
            current_chapter = _format_heading(lines[0])
            continue

        # Unwrap soft line breaks inside a block; split if a line clearly ends a paragraph
        buf: list[str] = []
        for idx, ln in enumerate(lines):
            if PAGE_NUM_RE.match(ln):
                continue
            buf.append(ln)
            is_last = idx == len(lines) - 1
            if not is_last and SENTENCE_END_RE.search(ln) and len(ln) < 62:
                # Short line ending with punctuation usually indicates an intentional paragraph break
                para = _clean_whitespace(" ".join(buf))
                if len(para) >= 15:
                    result.append((current_chapter, para))
                buf = []

        if buf:
            para = _clean_whitespace(" ".join(buf))
            if len(para) >= 15:
                result.append((current_chapter, para))

    return result


def parse_txt_bytes(data: bytes) -> list[tuple[str, str]]:
    text = data.decode("utf-8", errors="replace")
    return _split_paragraphs_with_headings(text)


def parse_pdf_bytes(data: bytes) -> list[tuple[str, str]]:
    doc = pymupdf.open(stream=data, filetype="pdf")
    toc = doc.get_toc() or []
    page_to_chapter: dict[int, str] = {}
    for level, title, page_num in toc:
        if level <= 2 and page_num >= 1 and page_num not in page_to_chapter:
            page_to_chapter[page_num] = title.strip()

    result: list[tuple[str, str]] = []
    current_chapter = ""

    for page_num, page in enumerate(doc, start=1):
        if page_num in page_to_chapter:
            current_chapter = page_to_chapter[page_num]

        page_height = page.rect.height or 800.0
        blocks = page.get_text("blocks") or []
        # Sort top-to-bottom, left-to-right; filter header (top 5%) & footer (bottom 6%)
        text_blocks = [
            b for b in blocks
            if b[6] == 0  # text block
            and b[1] > page_height * 0.045
            and b[3] < page_height * 0.945
        ]
        text_blocks.sort(key=lambda b: (round(b[1] / 12), b[0]))

        page_paras: list[tuple[str, str]] = []
        for b in text_blocks:
            raw_block = _dehyphenate(b[4])
            if PAGE_NUM_RE.match(raw_block.strip()):
                continue
            for ch, p in _split_paragraphs_with_headings(raw_block):
                if ch:
                    current_chapter = ch
                page_paras.append((ch or current_chapter or f"Page {page_num}", p))

        # Cross-page sentence continuation merge
        if result and page_paras:
            prev_ch, prev_txt = result[-1]
            next_ch, next_txt = page_paras[0]
            if (
                not SENTENCE_END_RE.search(prev_txt)
                and next_txt
                and (next_txt[0].islower() or next_txt[0] in ",;)")
            ):
                joined = f"{prev_txt[:-1]}{next_txt}" if prev_txt.endswith("-") else f"{prev_txt} {next_txt}"
                result[-1] = (prev_ch, _clean_whitespace(joined))
                page_paras = page_paras[1:]

        result.extend(page_paras)

    doc.close()
    return result


def parse_epub_bytes(data: bytes, tmp_path: Path) -> list[tuple[str, str]]:
    tmp_path.write_bytes(data)
    try:
        book = epub.read_epub(str(tmp_path))
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    result: list[tuple[str, str]] = []
    chapter_idx = 0
    for item in book.get_items_of_type(ITEM_DOCUMENT):
        soup = BeautifulSoup(item.get_content(), "html.parser")
        heading = soup.find(["h1", "h2", "h3"])
        chapter_title = _format_heading(heading.get_text(" ", strip=True)) if heading else f"Chapter {chapter_idx + 1}"
        paras = []
        for tag in soup.find_all(["p", "div"]):
            if tag.name == "div" and tag.find("p"):
                continue
            txt = _clean_whitespace(_dehyphenate(tag.get_text(" ", strip=True)))
            if len(txt) >= 20:
                paras.append(txt)
        if paras:
            chapter_idx += 1
            for p in paras:
                result.append((chapter_title, p))
    return result


def parse_url(url: str) -> Tuple[str, list[tuple[str, str]]]:
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        raise ValueError(f"Failed to fetch URL: {url}")
    metadata = trafilatura.extract_metadata(downloaded)
    title = (metadata.title if metadata and metadata.title else "") or url
    text = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
    if not text:
        raise ValueError("Could not extract readable text from URL")
    return title, _split_paragraphs_with_headings(text)
