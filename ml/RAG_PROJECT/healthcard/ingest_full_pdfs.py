"""Embed all local knowledge-base PDFs with page-aware source metadata.

This is idempotent: each PDF has a stable document ID and its old chunks are
replaced before new chunks are written. Pages without an embedded text layer
are OCR'd before chunking; pages with no usable OCR output are reported.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pypdf import PdfReader
import fitz

from ..config import RAGConfig
from ..ingestion.chunker import RecursiveChunker
from ..ingestion.document_loader import RawPage
from ..ingestion.ocr_extractor import OCRExtractor, is_scanned_page
from ..pipeline import RAGPipeline


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
KB_ROOT = PACKAGE_ROOT / "knowledge_base"
CATALOG_PATH = KB_ROOT / "source_catalog.json"
SUMMARY_PATH = KB_ROOT / "full_pdf_index.json"


def _sources(catalog: dict) -> dict[str, dict]:
    """Map normalized local PDF paths to their source-catalog entries."""
    result = {}
    for source in catalog.get("documents", []):
        rel = source.get("local_pdf")
        if not rel and str(source.get("local_file", "")).lower().endswith(".pdf"):
            rel = source["local_file"]
        if rel:
            result[Path(rel).as_posix().casefold()] = source
    return result


def ingest_full_pdfs() -> dict:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    sources = _sources(catalog)
    pdf_paths = sorted(KB_ROOT.rglob("*.pdf"))
    if not pdf_paths:
        raise ValueError(f"No PDFs found under {KB_ROOT}")

    config = RAGConfig()
    rag = RAGPipeline(config)
    # Preserve short captions and short final page fragments in the complete-PDF
    # corpus. The regular interactive ingestion threshold is too lossy here.
    config.chunking.min_chunk_size = 1
    chunker = RecursiveChunker(config.chunking)
    ocr = OCRExtractor()
    summary = {
        "status": "indexed",
        "collection": config.vector_store.collection_name,
        "pdf_count": 0,
        "pages_total": 0,
        "pages_with_text": 0,
        "pages_ocr_attempted": 0,
        "pages_ocr": 0,
        "pages_without_text": [],
        "characters_extracted": 0,
        "characters_ocr": 0,
        "chunks_stored": 0,
        "documents": [],
    }

    for pdf_path in pdf_paths:
        relative = pdf_path.relative_to(KB_ROOT).as_posix()
        source = sources.get(relative.casefold())
        if source is None:
            raise ValueError(
                f"PDF missing from source_catalog.json (add local_file/local_pdf): {relative}"
            )

        reader = PdfReader(str(pdf_path))
        raster_pdf = fitz.open(str(pdf_path))
        pages: list[RawPage] = []
        empty_pages = []
        ocr_page_numbers = []
        ocr_characters = 0
        offset = 0
        for page_no, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").replace("\x00", " ").strip()
            if not text:
                ocr_text = ocr.ocr_page(raster_pdf[page_no - 1]).strip()
                if ocr_text and not is_scanned_page(ocr_text):
                    text = ocr_text
                    ocr_page_numbers.append(page_no)
                    ocr_characters += len(text)
                else:
                    empty_pages.append(page_no)
            if text:
                pages.append(RawPage(page_number=page_no, text=text, char_offset=offset))
                offset += len(text) + 1
        raster_pdf.close()

        doc_id = hashlib.sha256(relative.casefold().encode("utf-8")).hexdigest()[:16]
        crop = pdf_path.parent.name.casefold()
        crop = {"citrus": "orange", "pepper": "bell_pepper"}.get(crop, crop)
        topic_tags = "soil_testing|soil_management" if crop == "soil" else (
            "symptoms|disease_management|soil_management"
        )
        page_total = len(reader.pages)
        chunks = chunker.chunk_pages(pages, {
            "doc_id": doc_id,
            "doc_name": pdf_path.name,
            "doc_path": str(pdf_path.resolve()),
            "doc_type": "pdf",
            "total_pages": page_total,
        })
        for chunk in chunks:
            meta = chunk.metadata
            meta.crop = crop
            meta.disease = ""
            meta.topic = ""
            meta.topic_tags = topic_tags
            meta.organisation = source.get("organisation", "")
            meta.year = int(source.get("year") or 0)
            meta.source_url = source.get("url", "")
            meta.source_title = source.get("title", "")

        rag.vector_store.delete_document(doc_id)
        stored = 0
        if chunks:
            embeddings = rag.embedder.embed_documents([chunk.text for chunk in chunks])
            stored = rag.vector_store.add_chunks(chunks, embeddings)

        summary["pdf_count"] += 1
        summary["pages_total"] += page_total
        summary["pages_with_text"] += len(pages)
        summary["pages_ocr_attempted"] += len(ocr_page_numbers) + len(empty_pages)
        summary["pages_ocr"] += len(ocr_page_numbers)
        summary["pages_without_text"].extend({"document": pdf_path.name, "page": p} for p in empty_pages)
        summary["characters_extracted"] += sum(len(p.text) for p in pages)
        summary["characters_ocr"] += ocr_characters
        summary["chunks_stored"] += stored
        summary["documents"].append({
            "id": source.get("id", ""),
            "file": relative,
            "title": source.get("title", pdf_path.stem),
            "pages": page_total,
            "pages_with_text": len(pages),
            "pages_ocr_attempted": len(ocr_page_numbers) + len(empty_pages),
            "pages_ocr": ocr_page_numbers,
            "pages_without_text": empty_pages,
            "chunks": stored,
            "doc_id": doc_id,
        })
        print(
            f"Indexed {relative}: {stored} chunks from {len(pages)}/{page_total} pages "
            f"({len(ocr_page_numbers)} OCR)"
        )

    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(ingest_full_pdfs(), indent=2, ensure_ascii=False))
