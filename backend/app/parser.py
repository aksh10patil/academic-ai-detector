"""In-memory, layout-aware document extraction for PDF, DOCX, and TXT files."""

from collections import Counter
import io
from pathlib import Path
import re

import pymupdf
from docx import Document

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

_ARXIV_STAMP_RE = re.compile(r"^\s*arXiv:\d{4}\.\d+", re.IGNORECASE)
_CAPTION_RE = re.compile(
    r"^\s*(?:Table|Figure|Fig\.)\s+\d+(?:\.\d+)?\s*[:.]",
    re.IGNORECASE,
)
_BOILERPLATE_RE = re.compile(
    r"(?:grants\s+permission\s+to\s+reproduce|equal\s+contribution|"
    r"preprint\.\s*under\s+review|published\s+as\s+a\s+conference\s+paper|"
    r"proceedings\s+of\s+the\s+\d+|corresponding\s+author)",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_FOOTNOTE_START_RE = re.compile(r"^(?:[*†‡§¶]|\d{1,2}[A-Z][a-z])")
_ABSTRACT_HEADING_RE = re.compile(r"^\s*abstract\s*:?\s*$", re.IGNORECASE)


def parse_document(file_bytes: bytes, filename: str) -> str:
    """Extract raw text from an uploaded PDF, DOCX, or TXT file in memory."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. Supported formats: .pdf, .docx, .txt"
        )

    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    if ext == ".pdf":
        text = _parse_pdf(file_bytes)
    elif ext == ".docx":
        text = _parse_docx(file_bytes)
    else:
        text = _parse_txt(file_bytes)

    if not text.strip():
        raise ValueError("No readable text could be extracted from the document.")

    return text


def _is_numeric_table_block(text: str) -> bool:
    tokens = text.split()
    if len(tokens) < 8:
        return False
    numeric_or_symbol = sum(
        1
        for tok in tokens
        if re.fullmatch(r"[\d.,%+\-±×·=/()\[\]<>~]+|10\d+|[A-Za-z]?\d+(?:\.\d+)?[KM]?", tok)
    )
    return (numeric_or_symbol / len(tokens)) > 0.45


def _rect_overlap_ratio(block_rect: pymupdf.Rect, table_rects: list[pymupdf.Rect]) -> float:
    block_area = block_rect.get_area()
    if block_area <= 0:
        return 0.0
    max_ratio = 0.0
    for trect in table_rects:
        inter = block_rect & trect
        if not inter.is_empty:
            max_ratio = max(max_ratio, inter.get_area() / block_area)
    return max_ratio


def _norm_margin_key(text: str) -> str:
    return re.sub(r"\d+", "#", " ".join(text.split()).lower())


def _parse_pdf(file_bytes: bytes) -> str:
    with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
        margin_counts: Counter[str] = Counter()
        raw_pages: list[tuple[float, list[tuple[pymupdf.Rect, str]], list[pymupdf.Rect]]] = []

        for page in doc:
            h = float(page.rect.height) or 792.0
            table_rects: list[pymupdf.Rect] = []
            try:
                tables = page.find_tables()
                for tbl in tables.tables:
                    r = pymupdf.Rect(tbl.bbox)
                    r.x0 -= 2
                    r.y0 -= 2
                    r.x1 += 2
                    r.y1 += 2
                    table_rects.append(r)
            except Exception:  # noqa: BLE001
                table_rects = []

            page_blocks: list[tuple[pymupdf.Rect, str]] = []
            for b in page.get_text("blocks"):
                x0, y0, x1, y1, text, _bno, btype = b
                if btype != 0 or not text or not text.strip():
                    continue
                rect = pymupdf.Rect(x0, y0, x1, y1)
                cleaned_block = text.strip()
                page_blocks.append((rect, cleaned_block))

                # Track short top/bottom margin lines to catch running headers/footers
                if (y1 / h <= 0.09 or y0 / h >= 0.90) and len(cleaned_block.split()) <= 20:
                    margin_counts[_norm_margin_key(cleaned_block)] += 1

            raw_pages.append((h, page_blocks, table_rects))

        repeated_margins = {k for k, v in margin_counts.items() if v >= 3}

        kept_blocks: list[str] = []
        for page_idx, (h, page_blocks, table_rects) in enumerate(raw_pages):
            for rect, text in page_blocks:
                words = text.split()
                if not words:
                    continue

                # Skip arXiv side stamps, emails, copyright notices
                if _ARXIV_STAMP_RE.match(text):
                    continue
                if _EMAIL_RE.search(text) and len(words) <= 45:
                    continue
                if _BOILERPLATE_RE.search(text) and len(words) <= 250:
                    continue

                # Skip detected PDF tables and dense numeric blocks
                if table_rects and _rect_overlap_ratio(rect, table_rects) > 0.45:
                    continue
                if _CAPTION_RE.match(text) or _is_numeric_table_block(text):
                    continue

                # Skip margin page numbers, running headers/footers, and bottom footnotes
                y0_rel = rect.y0 / h
                y1_rel = rect.y1 / h
                if (y1_rel <= 0.08 or y0_rel >= 0.91) and len(words) <= 25:
                    continue
                if (y1_rel <= 0.10 or y0_rel >= 0.89) and _norm_margin_key(text) in repeated_margins:
                    continue
                if y0_rel >= 0.84 and _FOOTNOTE_START_RE.match(text) and len(words) <= 60:
                    continue
                if len(words) == 1 and words[0].isdigit():
                    continue

                # Keep multi-line blocks cleanly separated when first line looks like a section number+title
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                if len(lines) >= 2 and lines[0].isdigit() and len(lines[1].split()) <= 8:
                    formatted = f"{lines[0]} {lines[1]}\n\n" + "\n".join(lines[2:])
                    kept_blocks.append(formatted.strip())
                else:
                    kept_blocks.append(text)

                # If we hit a standalone 'Abstract' heading on page 1, drop earlier title/author blocks
                if page_idx == 0 and _ABSTRACT_HEADING_RE.match(text):
                    prior_words = sum(len(b.split()) for b in kept_blocks[:-1])
                    if prior_words < 250:
                        kept_blocks = [kept_blocks[-1]]

        # Join blocks, re-attaching sentences broken across page/table boundaries
        merged: list[str] = []
        for block in kept_blocks:
            if (
                merged
                and not merged[-1].rstrip().endswith((".", "!", "?", ":"))
                and block[0].islower()
            ):
                merged[-1] = f"{merged[-1]} {block}"
            else:
                merged.append(block)

        return "\n\n".join(merged)


def _parse_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    parts: list[str] = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
    return "\n\n".join(parts)


def _parse_txt(file_bytes: bytes) -> str:
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return file_bytes.decode("latin-1", errors="replace")
