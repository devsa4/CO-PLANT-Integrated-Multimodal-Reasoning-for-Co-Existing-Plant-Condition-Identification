"""
document_loader.py — Load any supported document into a list of RawPage objects.

Each RawPage carries:
  - page_number  : 1-indexed page (PDFs) or pseudo-page (text files)
  - text         : extracted plain text
  - char_offset  : character position of this page in the full document stream

Supported formats: .pdf  .txt  .md  .csv  .html  .docx
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


# ─── Data model ───────────────────────────────────────────────────────────────

@dataclass
class RawPage:
    page_number: int    # 1-indexed
    text: str
    char_offset: int    # byte offset of this page from the start of the doc


# ─── Helpers ──────────────────────────────────────────────────────────────────

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".csv", ".html", ".docx"}

# Pseudo-page size for plain-text files (characters)
_TEXT_PAGE_SIZE = 3_000


def _doc_id(path: str) -> str:
    """
    Stable fingerprint: MD5 of 'absolute_path:mtime:size'.
    Changing the file produces a new ID; same file never re-ingested.
    """
    stat = os.stat(path)
    raw = f"{os.path.abspath(path)}:{stat.st_mtime:.3f}:{stat.st_size}"
    return hashlib.md5(raw.encode()).hexdigest()[:16]


def _text_to_pseudo_pages(text: str) -> List[RawPage]:
    """
    Split a plain-text blob into pseudo-pages at paragraph boundaries,
    each up to _TEXT_PAGE_SIZE characters.
    """
    pages: List[RawPage] = []
    offset = 0
    page_num = 1

    while offset < len(text):
        end = min(offset + _TEXT_PAGE_SIZE, len(text))
        # try to split at a paragraph boundary
        if end < len(text):
            split = text.rfind("\n\n", offset, end)
            if split == -1:
                split = text.rfind("\n", offset, end)
            if split > offset:
                end = split + 1

        chunk = text[offset:end].strip()
        if chunk:
            pages.append(RawPage(
                page_number=page_num,
                text=chunk,
                char_offset=offset,
            ))
            page_num += 1
        offset = end

    return pages


# ─── Main loader ──────────────────────────────────────────────────────────────

class DocumentLoader:
    """
    Unified loader: call `.load(path)` for any supported file.

    Returns
    -------
    pages    : List[RawPage]
    doc_info : dict  — document-level metadata (doc_id, doc_name, …)
    """

    def load(self, file_path: str) -> Tuple[List[RawPage], Dict]:
        path = Path(file_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported extension '{ext}'. "
                f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )

        loader_map = {
            ".pdf":  self._load_pdf,
            ".txt":  self._load_text_file,
            ".md":   self._load_text_file,
            ".csv":  self._load_text_file,
            ".html": self._load_html,
            ".docx": self._load_docx,
        }

        pages = loader_map[ext](str(path))

        doc_info: Dict = {
            "doc_id":      _doc_id(str(path)),
            "doc_name":    path.name,
            "doc_path":    str(path),
            "doc_type":    ext.lstrip("."),
            "total_pages": len(pages),
        }
        return pages, doc_info

    # ─── Format-specific loaders ──────────────────────────────────────────

    def _load_pdf(self, path: str) -> List[RawPage]:
        """
        Primary: pdfplumber (accurate positions, handles tables well).
        Any page with little/no text is treated as scanned and sent
        through Tesseract OCR instead of being silently dropped.
        """
        from .ocr_extractor import is_scanned_page, OCRExtractor

        pages: List[RawPage] = []
        char_offset = 0
        scanned_page_nums: List[int] = []
        page_texts: Dict[int, str] = {}

        # ── pdfplumber pass — extract text, flag scanned pages ─────────────
        try:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    text = (page.extract_text(x_tolerance=3, y_tolerance=3) or "").strip()
                    if is_scanned_page(text):
                        scanned_page_nums.append(page_num)
                    else:
                        page_texts[page_num] = text
        except ImportError:
            raise ImportError(
                "pdfplumber is required. Install: pip install pdfplumber"
            )

        # ── OCR pass — only for pages flagged as scanned ───────────────────
        if scanned_page_nums:
            print(f"  ↳ 🔍 {len(scanned_page_nums)} scanned page(s) detected — running OCR…")
            try:
                extractor = OCRExtractor()
                ocr_results = extractor.ocr_pdf_scanned_pages(path, scanned_page_nums)
                for page_num, ocr_text in ocr_results.items():
                    if ocr_text.strip():
                        page_texts[page_num] = ocr_text.strip()
                print(f"  ↳ ✅ OCR complete")
            except ImportError as exc:
                print(f"  ↳ ⚠️  Skipping OCR — {exc}")

        # ── Assemble pages in correct order with running char_offset ───────
        for page_num in sorted(page_texts.keys()):
            text = page_texts[page_num]
            pages.append(RawPage(
                page_number=page_num,
                text=text,
                char_offset=char_offset,
            ))
            char_offset += len(text) + 1

        return pages

    def _load_text_file(self, path: str) -> List[RawPage]:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        return _text_to_pseudo_pages(text)

    def _load_html(self, path: str) -> List[RawPage]:
        try:
            from bs4 import BeautifulSoup
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                soup = BeautifulSoup(fh.read(), "html.parser")
            for tag in soup(["script", "style", "nav", "footer"]):
                tag.decompose()
            text = soup.get_text(separator="\n", strip=True)
        except ImportError:
            # plain fallback: strip tags with regex
            import re
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
            text = re.sub(r"<[^>]+>", " ", raw)

        return _text_to_pseudo_pages(text)

    def _load_docx(self, path: str) -> List[RawPage]:
        try:
            from docx import Document
        except ImportError:
            raise ImportError("Install python-docx:  pip install python-docx")

        doc = Document(path)
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        text = "\n\n".join(paragraphs)
        return _text_to_pseudo_pages(text)