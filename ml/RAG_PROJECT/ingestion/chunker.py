"""
chunker.py — Recursive character-level text splitter with metadata preservation.

Strategy
--------
1. Try to split at paragraph boundaries (\\n\\n) first, keeping chunks ≤ chunk_size.
2. Fall back progressively to sentence → clause → word boundaries.
3. Apply a sliding window overlap so context is never lost at chunk edges.
4. Record exact start/end lines and character offsets for every chunk.
5. Detect the nearest section heading (Markdown ##, ALL-CAPS, or numbered) and
   attach it as section_heading metadata.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .document_loader import RawPage
from .metadata import ChunkMetadata
from ..config import ChunkingConfig


# ─── Data model ───────────────────────────────────────────────────────────────

@dataclass
class TextChunk:
    text: str
    metadata: ChunkMetadata


# ─── Heading detection ────────────────────────────────────────────────────────

_HEADING_RE = re.compile(
    r"(?m)^(?:"
    r"#{1,6}\s+.+?"           # Markdown headings: ## Introduction
    r"|[A-Z][A-Z ]{4,59}\n"   # ALL-CAPS headings: EXECUTIVE SUMMARY
    r"|(?:\d+\.)+\d*\s+[A-Z].{4,59}\n"  # Numbered: 2.1 Background
    r")"
)


def _nearest_heading(page_text: str, chunk_start: int) -> str:
    """Return the nearest heading that precedes `chunk_start` in the page."""
    best = ""
    for m in _HEADING_RE.finditer(page_text):
        if m.start() <= chunk_start:
            heading = m.group(0).strip().lstrip("#").strip()
            if heading:
                best = heading[:80]
        else:
            break
    return best


# ─── Line number utilities ────────────────────────────────────────────────────

def _line_range(page_text: str, char_start: int, char_end: int) -> Tuple[int, int]:
    """Return (start_line, end_line), both 1-indexed, within page_text."""
    start_line = page_text[:char_start].count("\n") + 1
    end_line   = page_text[:char_end].count("\n")   + 1
    return start_line, end_line


# ─── Core splitter ────────────────────────────────────────────────────────────

class RecursiveChunker:
    """
    Splits pages into overlapping text chunks while preserving provenance.

    Usage
    -----
    chunker = RecursiveChunker(config)
    chunks  = chunker.chunk_pages(pages, doc_info)
    """

    def __init__(self, config: ChunkingConfig):
        self.cfg = config

    # ── Public API ────────────────────────────────────────────────────────

    def chunk_pages(
        self,
        pages: List[RawPage],
        doc_info: Dict,
    ) -> List[TextChunk]:
        """Process all pages of a document into chunks."""
        all_chunks: List[TextChunk] = []
        global_idx = 0

        for page in pages:
            page_chunks = self._chunk_page(page, doc_info, global_idx)
            all_chunks.extend(page_chunks)
            global_idx += len(page_chunks)

        return all_chunks

    # ── Per-page processing ───────────────────────────────────────────────

    def _chunk_page(
        self,
        page: RawPage,
        doc_info: Dict,
        global_start: int,
    ) -> List[TextChunk]:
        text = page.text
        splits = self._recursive_split(text, self.cfg.chunk_size)

        chunks: List[TextChunk] = []
        search_from = 0   # rolling cursor to find each split in the page text

        for local_idx, split_text in enumerate(splits):
            stripped = split_text.strip()
            if len(stripped) < self.cfg.min_chunk_size:
                continue

            # Locate this split inside the page text
            pos = text.find(stripped, search_from)
            if pos == -1:
                pos = search_from   # safety fallback

            char_start_in_page = pos
            char_end_in_page   = pos + len(stripped)

            start_line, end_line = _line_range(text, char_start_in_page, char_end_in_page)
            section              = _nearest_heading(text, char_start_in_page)

            metadata = ChunkMetadata(
                doc_id              = doc_info["doc_id"],
                doc_name            = doc_info["doc_name"],
                doc_path            = doc_info["doc_path"],
                doc_type            = doc_info["doc_type"],
                page_number         = page.page_number,
                page_total          = doc_info.get("total_pages", 0),
                chunk_index         = local_idx,
                chunk_global_index  = global_start + len(chunks),
                start_line          = start_line,
                end_line            = end_line,
                char_start          = page.char_offset + char_start_in_page,
                char_end            = page.char_offset + char_end_in_page,
                section_heading     = section,
                chunk_size          = len(stripped),
                word_count          = len(stripped.split()),
            )

            chunks.append(TextChunk(text=stripped, metadata=metadata))

            # Advance cursor, keeping overlap for the next split
            advance   = max(1, len(stripped) - self.cfg.chunk_overlap)
            search_from = pos + advance

        return chunks

    # ── Recursive splitting ───────────────────────────────────────────────

    def _recursive_split(self, text: str, max_size: int) -> List[str]:
        """
        Try separators from coarsest to finest.
        If a piece is still too long after splitting, recurse.
        """
        if len(text) <= max_size:
            return [text] if text.strip() else []

        for sep in self.cfg.separators:
            if sep not in text:
                continue

            raw_parts = text.split(sep)
            result: List[str] = []
            current = ""

            for part in raw_parts:
                candidate = (current + sep + part) if current else part
                if len(candidate) <= max_size:
                    current = candidate
                else:
                    if current.strip():
                        result.append(current)
                    # Part may itself exceed max_size — recurse
                    if len(part) > max_size:
                        result.extend(self._recursive_split(part, max_size))
                        current = ""
                    else:
                        current = part

            if current.strip():
                result.append(current)

            if result:
                return [r for r in result if r.strip()]

        # Hard split (last resort — no separator worked)
        step = max(1, max_size - self.cfg.chunk_overlap)
        return [
            text[i: i + max_size]
            for i in range(0, len(text), step)
            if text[i: i + max_size].strip()
        ]
