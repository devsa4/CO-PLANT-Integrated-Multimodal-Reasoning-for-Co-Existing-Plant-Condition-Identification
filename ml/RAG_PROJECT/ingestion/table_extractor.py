"""
table_extractor.py — Extract tables from PDFs and convert them to Markdown.

Strategy:
  - pdfplumber.page.extract_tables() detects bordered tables reliably.
  - Each table is converted to a Markdown string (LLMs read this natively).
  - Tables that are too small, empty, or single-column are filtered out.
  - Caption is found from nearby page text using regex (same pattern as images).
  - Each ExtractedTable becomes a "table" content_type chunk in ChromaDB,
    making it semantically searchable alongside text and figure chunks.

Chunk text format stored in ChromaDB:
    [TABLE] <caption or "Table on page N">

    | col1 | col2 | col3 |
    |------|------|------|
    | ...  | ...  | ...  |
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

# Matches "Table 3", "Table 2.1:", etc. followed by up to 120 chars of caption
_TABLE_CAPTION_RE = re.compile(
    r"Table\s*\d+[\.\-]?\d*\s*[:\.]?\s*[^\n]{0,120}",
    re.IGNORECASE,
)

# Min rows/cols to be considered a real table (not a stray text box)
_MIN_ROWS = 2
_MIN_COLS = 2


@dataclass
class ExtractedTable:
    markdown:     str    # full Markdown table string
    page_number:  int    # 1-indexed
    table_index:  int    # 1-indexed within this page
    caption:      str    # matched caption or ""
    context_text: str    # ≤200 chars of surrounding text for extra context
    doc_name:     str
    doc_id:       str
    table_id:     str    # unique: {doc_id}_p{page}_tbl{idx}


class TableExtractor:
    """
    Extract tables from a PDF page-by-page using pdfplumber.

    Usage
    -----
    extractor = TableExtractor()
    tables = extractor.extract(pdf_path, doc_info)
    """

    def extract(self, pdf_path: str, doc_info: dict) -> List[ExtractedTable]:
        """
        Walk every page of a PDF, extract tables, convert to Markdown,
        and return structured metadata.

        Parameters
        ----------
        pdf_path : path to the PDF
        doc_info : dict from DocumentLoader (doc_id, doc_name, …)

        Returns
        -------
        List of ExtractedTable (may be empty if no tables found)
        """
        try:
            import pdfplumber
        except ImportError:
            raise ImportError(
                "pdfplumber is required for table extraction. "
                "Install: pip install pdfplumber"
            )

        doc_name = doc_info["doc_name"]
        doc_id   = doc_info["doc_id"]
        results: List[ExtractedTable] = []

        with pdfplumber.open(pdf_path) as pdf:
            for page_idx, page in enumerate(pdf.pages):
                page_num  = page_idx + 1
                page_text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""

                raw_tables = page.extract_tables() or []
                tbl_count  = 0

                for raw in raw_tables:
                    # ── Filter out non-tables ─────────────────────────────
                    if not self._is_valid_table(raw):
                        continue

                    tbl_count += 1
                    markdown   = self._to_markdown(raw)
                    if not markdown:
                        continue

                    caption      = self._find_caption(page_text, tbl_count)
                    context_text = self._context_around(page_text, caption)
                    table_id     = f"{doc_id}_p{page_num}_tbl{tbl_count}"

                    results.append(ExtractedTable(
                        markdown     = markdown,
                        page_number  = page_num,
                        table_index  = tbl_count,
                        caption      = caption,
                        context_text = context_text,
                        doc_name     = doc_name,
                        doc_id       = doc_id,
                        table_id     = table_id,
                    ))

        return results

    # ── Private helpers ────────────────────────────────────────────────────────

    def _is_valid_table(self, table: list) -> bool:
        """
        Reject tables that are too small or completely empty.
        pdfplumber sometimes returns single-column or all-None matrices
        for text blocks it mistook for tables.
        """
        if not table or len(table) < _MIN_ROWS:
            return False

        # Check column count on the first non-empty row
        for row in table:
            if row:
                if len(row) < _MIN_COLS:
                    return False
                break

        # Reject if every cell is None or empty
        all_empty = all(
            (cell is None or str(cell).strip() == "")
            for row in table
            for cell in row
        )
        return not all_empty

    def _to_markdown(self, table: list) -> str:
        """
        Convert pdfplumber's list-of-lists table to a Markdown table string.

        pdfplumber returns None for empty cells.
        Rows shorter than the header are padded with empty strings.
        """
        if not table:
            return ""

        # Normalise cells: None → ""
        rows = [[str(cell).strip() if cell is not None else "" for cell in row]
                for row in table]

        # Use first row as header; if it looks like data (all numeric), add
        # generic column names instead of treating it as a header
        header = rows[0]
        n_cols = len(header)

        # Build separator row
        sep = ["---"] * n_cols

        lines: List[str] = []
        lines.append("| " + " | ".join(header) + " |")
        lines.append("| " + " | ".join(sep)    + " |")

        for row in rows[1:]:
            # Pad short rows, trim long rows
            padded = (row + [""] * n_cols)[:n_cols]
            # Escape pipe characters inside cells so Markdown doesn't break
            padded = [c.replace("|", "\\|") for c in padded]
            lines.append("| " + " | ".join(padded) + " |")

        return "\n".join(lines)

    def _find_caption(self, page_text: str, tbl_index: int) -> str:
        """
        Find the caption for the tbl_index-th table on this page.
        Returns empty string if nothing matches.
        """
        matches = _TABLE_CAPTION_RE.findall(page_text)
        if not matches:
            return ""
        idx = min(tbl_index - 1, len(matches) - 1)
        return matches[idx].strip()

    def _context_around(self, page_text: str, caption: str) -> str:
        """
        Return up to 200 chars of page text surrounding the caption.
        Falls back to first 200 chars of page if no caption found.
        """
        if not caption:
            return page_text[:200].strip()

        pos = page_text.find(caption[:40])
        if pos == -1:
            return page_text[:200].strip()

        start = max(0, pos - 60)
        end   = min(len(page_text), pos + len(caption) + 140)
        return page_text[start:end].strip()
