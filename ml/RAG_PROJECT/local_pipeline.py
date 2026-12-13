"""
rag_pipeline_local.py — LocalEmbedder-aware pipeline variant.

This module wraps RAGPipeline to handle the extra fit_transform step
required by LocalEmbedder before the first ingestion.

In production (sentence-transformers), use RAGPipeline directly.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

from .config import RAGConfig
from .pipeline import RAGPipeline
from .ingestion.document_loader import SUPPORTED_EXTENSIONS, DocumentLoader
from .ingestion.metadata import RAGResponse


class LocalRAGPipeline(RAGPipeline):
    """
    RAGPipeline subclass that uses LocalEmbedder (offline TF-IDF+SVD).

    Key difference: the vectoriser must be FIT on the full corpus before
    any individual chunk can be embedded. We collect all text first, fit,
    then embed and store in a single pass.
    """

    def __init__(self, config: Optional[RAGConfig] = None):
        cfg = config or RAGConfig()
        cfg.embedding.backend = "local"
        super().__init__(config=cfg)

        # Replace the default Embedder with LocalEmbedder
        from .embedding.local_embedder import LocalEmbedder
        self.local_emb = LocalEmbedder(
            n_components = cfg.embedding.local_n_components,
            persist_path = cfg.embedding.local_persist_path,
        )
        # Patch the retriever to use local_emb for query embedding
        self._use_local = True

    # ── Override ingest to use fit_transform ──────────────────────────────

    def ingest(self, file_path: str, force_reingest: bool = False) -> Dict[str, Any]:
        import time
        from pathlib import Path
        t0   = time.perf_counter()
        name = Path(file_path).name
        print(f"\n📄 Ingesting '{name}'…")

        pages, doc_info = self.loader.load(file_path)
        print(f"  ↳ {len(pages)} page(s) extracted")

        if not force_reingest and self.vector_store.document_exists(doc_info["doc_id"]):
            print(f"  ↳ Already indexed — skipping")
            return {"status": "skipped", "doc_name": name}

        if force_reingest:
            removed = self.vector_store.delete_document(doc_info["doc_id"])
            if removed:
                print(f"  ↳ Removed {removed} old chunks")

        chunks = self.chunker.chunk_pages(pages, doc_info)
        print(f"  ↳ {len(chunks)} chunks created")
        if not chunks:
            return {"status": "empty", "doc_name": name}

        texts      = [c.text for c in chunks]
        embeddings = self.local_emb.fit_transform(texts)

        added   = self.vector_store.add_chunks(chunks, embeddings)
        elapsed = round(time.perf_counter() - t0, 2)
        print(f"  ↳ ✅ {added} chunks stored  [{elapsed}s]")

        return {
            "status": "ingested", "doc_name": name,
            "doc_id": doc_info["doc_id"],
            "pages": len(pages), "chunks": added, "elapsed_s": elapsed,
        }

    # ── Override query to use local embed_query ───────────────────────────

    def query(
        self,
        question: str,
        top_k: Optional[int] = None,
        filter_doc_name: Optional[str] = None,
    ) -> RAGResponse:
        import time
        print(f"\n🔍 Query: {question[:90]}{'…' if len(question)>90 else ''}")
        t0 = time.perf_counter()

        # Use local embedder for query
        k          = top_k or self.config.retrieval.top_k
        query_emb  = self.local_emb.embed_query(question)
        fetch_k    = k * self.config.retrieval.fetch_k_multiplier

        from .storage.vector_store import SearchResult
        from .retrieval.retriever import _mmr_select
        from .ingestion.metadata import ChunkMetadata, RetrievedChunk

        raw = self.vector_store.search(
            query_embedding  = query_emb,
            top_k            = fetch_k,
            score_threshold  = self.config.retrieval.score_threshold,
            filter_doc_name  = filter_doc_name,
        )

        if not raw:
            print("  ↳ ⚠️  No relevant chunks found.")
            return RAGResponse(
                answer="No relevant documents found for your query.",
                sources=[], query=question, model_used=self.llm.model_name,
            )

        if self.config.retrieval.use_mmr and len(raw) > k:
            cand_embs = self.local_emb.embed_documents([r[0] for r in raw])
            raw = _mmr_select(raw, cand_embs, k, self.config.retrieval.mmr_lambda)
        else:
            raw = raw[:k]

        unique_docs = len(set(r[2].get("doc_name","") for r in raw))
        print(f"  ↳ {len(raw)} chunks from {unique_docs} document(s)")

        chunks = []
        for rank, (text, score, meta_dict) in enumerate(raw, start=1):
            metadata = ChunkMetadata.from_chroma_dict(meta_dict)
            chunks.append(RetrievedChunk(
                text=text, metadata=metadata,
                similarity_score=round(score, 4), rank=rank,
            ))
            print(f"     [{rank}] {metadata.doc_name}  p.{metadata.page_number}  score={score:.4f}")

        answer  = self.llm.generate(question, chunks)
        elapsed = round(time.perf_counter() - t0, 2)
        print(f"  ↳ ✅ Answer ready  [{elapsed}s]")

        return RAGResponse(
            answer=answer, sources=chunks,
            query=question, model_used=self.llm.model_name,
        )
