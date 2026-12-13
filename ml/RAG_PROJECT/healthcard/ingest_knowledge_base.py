"""Create/update the Chroma index from reviewed manifest excerpts only."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..config import RAGConfig
from ..ingestion.chunker import TextChunk
from ..ingestion.metadata import ChunkMetadata
from ..pipeline import RAGPipeline


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = PACKAGE_ROOT / "knowledge_base" / "manifest.json"


def ingest_manifest() -> dict:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    config = RAGConfig()
    rag = RAGPipeline(config)
    chunks: list[TextChunk] = []
    doc_ids: list[str] = []

    for source in manifest["documents"]:
        pdf_path = (PACKAGE_ROOT / "knowledge_base" / source["local_file"]).resolve()
        if not pdf_path.is_file():
            raise FileNotFoundError(f"Manifest source file is missing: {pdf_path}")
        doc_id = hashlib.sha256(source["id"].encode("utf-8")).hexdigest()[:16]
        doc_ids.append(doc_id)
        topic_tags = "|".join(source.get("topic_tags", []))
        for index, passage in enumerate(source["passages"]):
            text = " ".join(passage["text"].split())
            metadata = ChunkMetadata(
                doc_id=doc_id,
                doc_name=source["document"],
                doc_path=str(pdf_path),
                doc_type="pdf" if pdf_path.suffix.lower() == ".pdf" else "text",
                crop=source["crop"],
                disease=passage.get("disease_override", source.get("disease", "")),
                topic=passage["topic"],
                topic_tags=topic_tags,
                organisation=source["organisation"],
                year=int(source["year"] or 0),
                source_url=source["url"],
                source_title=source["document"],
                page_number=int(passage["page"]) if passage.get("page") is not None else 0,
                page_total=int(source.get("page_total", 0)),
                chunk_index=index,
                chunk_global_index=len(chunks),
                content_type="text",
                chunk_size=len(text),
                word_count=len(text.split()),
            )
            chunks.append(TextChunk(text=text, metadata=metadata))

    if not chunks:
        raise ValueError("The knowledge-base manifest contains no passages to embed.")

    texts = [chunk.text for chunk in chunks]
    embeddings = rag.embedder.embed_documents(texts)

    # Replace only documents owned by this manifest. Source PDFs remain untouched.
    for doc_id in doc_ids:
        rag.vector_store.delete_document(doc_id)
    stored = rag.vector_store.add_chunks(chunks, embeddings)
    return {
        "status": "indexed",
        "documents": len(doc_ids),
        "reviewed_passages": len(chunks),
        "chunks_stored": stored,
        "vector_store": config.vector_store.persist_dir,
        "collection": config.vector_store.collection_name,
    }


if __name__ == "__main__":
    print(json.dumps(ingest_manifest(), indent=2))
