"""
metadata.py — All data schemas for chunk provenance and RAG responses.

ChunkMetadata  : every piece of location info stored alongside a vector
RetrievedChunk : a chunk enriched with its retrieval score + rank
RAGResponse    : the final answer object with full citations
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List


# ─── Chunk Metadata ───────────────────────────────────────────────────────────

@dataclass
class ChunkMetadata:
    """
    Complete provenance record for one text chunk.
    Stored alongside each vector in ChromaDB.
    """

    # ── Source identification ──────────────────────────────────────────────
    doc_id: str          # MD5 of filepath+mtime+size — stable dedup key
    doc_name: str        # e.g. "annual_report_2024.pdf"
    doc_path: str        # absolute path at ingestion time
    doc_type: str        # "pdf" | "txt" | "md" | "docx" | "html" | "csv"

    # ── Knowledge-base manifest tags ─────────────────────────────────────
    crop: str = ""
    disease: str = ""
    topic: str = ""
    topic_tags: str = ""
    organisation: str = ""
    year: int = 0
    source_url: str = ""
    source_title: str = ""

    # ── Location within document ───────────────────────────────────────────
    page_number: int = 0          # 1-indexed; 0 = single-page / not applicable
    page_total: int = 0           # total pages in the source document
    chunk_index: int = 0          # 0-indexed position of this chunk within its page
    chunk_global_index: int = 0   # 0-indexed position across the entire document

    # ── Line-level provenance ──────────────────────────────────────────────
    start_line: int = 0           # 1-indexed start line within the page
    end_line: int = 0             # 1-indexed end line within the page

    # ── Character offsets (relative to full document text) ────────────────
    char_start: int = 0
    char_end: int = 0

    # ── Semantic context ───────────────────────────────────────────────────
    section_heading: str = ""     # nearest preceding heading (if detectable)

    # ── Content type ───────────────────────────────────────────────────────
    content_type: str = "text"
    image_path:   str = ""
    image_id:     str = ""
    table_id:     str = ""
    caption:      str = ""
    file_path:    str = ""

    # ── Administrative ─────────────────────────────────────────────────────
    ingested_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    chunk_size: int = 0           # character count of this chunk
    word_count: int = 0           # word count of this chunk

    # ─── ChromaDB serialisation ───────────────────────────────────────────

    def to_chroma_dict(self) -> Dict[str, Any]:
        """
        Flatten to a dict ChromaDB can store.
        ChromaDB metadata values must be str | int | float | bool only.
        """
        raw = asdict(self)
        return {
            k: v if isinstance(v, (int, float, bool)) else str(v)
            for k, v in raw.items()
        }

    @classmethod
    def from_chroma_dict(cls, d: Dict[str, Any]) -> "ChunkMetadata":
        """Reconstruct from a ChromaDB metadata dict."""
        return cls(
            doc_id=str(d.get("doc_id", "")),
            doc_name=str(d.get("doc_name", "")),
            doc_path=str(d.get("doc_path", "")),
            doc_type=str(d.get("doc_type", "")),
            crop=str(d.get("crop", "")),
            disease=str(d.get("disease", "")),
            topic=str(d.get("topic", "")),
            topic_tags=str(d.get("topic_tags", "")),
            organisation=str(d.get("organisation", "")),
            year=int(d.get("year", 0)),
            source_url=str(d.get("source_url", "")),
            source_title=str(d.get("source_title", "")),
            page_number=int(d.get("page_number", 0)),
            page_total=int(d.get("page_total", 0)),
            chunk_index=int(d.get("chunk_index", 0)),
            chunk_global_index=int(d.get("chunk_global_index", 0)),
            start_line=int(d.get("start_line", 0)),
            end_line=int(d.get("end_line", 0)),
            char_start=int(d.get("char_start", 0)),
            char_end=int(d.get("char_end", 0)),
            section_heading=str(d.get("section_heading", "")),
            content_type=str(d.get("content_type", "text")),
            image_path=str(d.get("image_path", "")),
            image_id=str(d.get("image_id", "")),
            table_id=str(d.get("table_id", "")),
            caption=str(d.get("caption", "")),
            file_path=str(d.get("file_path", "")),
            ingested_at=str(d.get("ingested_at", "")),
            chunk_size=int(d.get("chunk_size", 0)),
            word_count=int(d.get("word_count", 0)),
        )


# ─── Retrieved Chunk (query-time) ─────────────────────────────────────────────

@dataclass
class RetrievedChunk:
    """A chunk returned by the vector store, enriched with retrieval scores."""
    text: str
    metadata: ChunkMetadata
    similarity_score: float   # cosine similarity [0.0 – 1.0]
    rank: int                 # 1-indexed rank among retrieved results

    def to_citation(self) -> str:
        """Human-readable single-line citation."""
        m = self.metadata
        icon = "🖼 " if m.content_type == "figure" else "📄 "
        parts = [f"{icon}{m.doc_name}"]
        if m.page_number:
            parts.append(f"p.{m.page_number}/{m.page_total or '?'}")
        if m.content_type == "figure":
            if m.section_heading:
                parts.append(m.section_heading[:60])
        else:
            if m.start_line:
                parts.append(f"lines {m.start_line}–{m.end_line}")
            if m.section_heading:
                parts.append(f"§ {m.section_heading[:60]}")
        parts.append(f"score={self.similarity_score:.3f}")
        return "  ·  ".join(parts)

    def to_dict(self) -> Dict[str, Any]:
        m = self.metadata
        return {
            "rank": self.rank,
            "similarity_score": round(self.similarity_score, 4),
            "text_snippet": self.text[:400],
            "full_text_length": len(self.text),
            "metadata": {
                "doc_id": m.doc_id,
                "doc_name": m.doc_name,
                "doc_type": m.doc_type,
                "page_number": m.page_number,
                "page_total": m.page_total,
                "chunk_index": m.chunk_index,
                "chunk_global_index": m.chunk_global_index,
                "start_line": m.start_line,
                "end_line": m.end_line,
                "char_start": m.char_start,
                "char_end": m.char_end,
                "section_heading": m.section_heading,
                "ingested_at": m.ingested_at,
                "chunk_size": m.chunk_size,
                "word_count": m.word_count,
            },
        }


# ─── RAG Response ─────────────────────────────────────────────────────────────

@dataclass
class RAGResponse:
    """
    The final output of a RAG query: the answer plus full provenance metadata
    for every source chunk the LLM was shown.
    """
    answer: str
    sources: List[RetrievedChunk]
    query: str
    model_used: str
    retrieved_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    # ─── Formatted output ─────────────────────────────────────────────────

    def format_with_metadata(self) -> str:
        """Pretty-print the answer followed by a full source breakdown."""
        sep = "─" * 64
        lines = [
            self.answer,
            "",
            sep,
            "📚  Sources & References",
            sep,
        ]

        for chunk in self.sources:
            lines.append(f"\n[{chunk.rank}]  {chunk.to_citation()}")
            snippet = chunk.text[:280].replace("\n", " ").strip()
            if len(chunk.text) > 280:
                snippet += "…"
            lines.append(f'      └─ "{snippet}"')

        lines += [
            "",
            sep,
            f"🤖  Model       : {self.model_used}",
            f"🔢  Chunks used : {len(self.sources)}",
            f"📂  Docs cited  : {len(set(c.metadata.doc_name for c in self.sources))}",
            f"⏱️   Retrieved   : {self.retrieved_at}",
        ]
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        """Serialise to a plain dict (JSON-ready)."""
        return {
            "answer": self.answer,
            "query": self.query,
            "model_used": self.model_used,
            "retrieved_at": self.retrieved_at,
            "chunk_count": len(self.sources),
            "sources": [c.to_dict() for c in self.sources],
        }
