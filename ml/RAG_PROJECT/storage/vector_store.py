"""
vector_store.py — ChromaDB wrapper for persistent vector storage.

ChromaDB is free, local, and persists to disk automatically.
Every chunk is stored with its full ChunkMetadata alongside the vector.

Key design decisions
--------------------
• distance_metric = "cosine"  → similarity = 1 − distance (all values 0–1)
• Over-fetch by fetch_k_multiplier so MMR can do its job downstream
• Dedup via doc_id: re-ingesting the same file is a no-op unless forced
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..config import VectorStoreConfig
from ..ingestion.chunker import TextChunk


# Return type of search(): (text, cosine_similarity, metadata_dict)
SearchResult = Tuple[str, float, Dict[str, Any]]


class ChromaVectorStore:
    """
    Persistent ChromaDB-backed store.

    Usage
    -----
    store = ChromaVectorStore(config)
    store.add_chunks(chunks, embeddings)
    results = store.search(query_embedding, top_k=5)
    """

    def __init__(self, config: VectorStoreConfig):
        self.cfg = config
        self._client     = None
        self._collection = None

    # ── Lazy init ─────────────────────────────────────────────────────────

    @property
    def collection(self):
        if self._collection is None:
            import chromadb
            from chromadb.config import Settings

            self._client = chromadb.PersistentClient(
                path    = self.cfg.persist_dir,
                settings= Settings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name    = self.cfg.collection_name,
                metadata= {"hnsw:space": self.cfg.distance_metric},
            )
            n = self._collection.count()
            # ASCII-only console output avoids Windows cp1252 encoding failures
            # when this property is used during retrieval in the API process.
            print(f"  [ChromaDB] Ready — collection '{self.cfg.collection_name}' ({n} chunks)")
        return self._collection

    # ── Write ─────────────────────────────────────────────────────────────

    def add_chunks(
        self,
        chunks: List[TextChunk],
        embeddings: np.ndarray,
    ) -> int:
        """
        Store chunks + pre-computed embeddings.
        Returns the number of chunks successfully added.
        """
        if not chunks:
            return 0

        ids        = [str(uuid.uuid4()) for _ in chunks]
        documents  = [c.text                       for c in chunks]
        metadatas  = [c.metadata.to_chroma_dict()  for c in chunks]
        emb_list   = embeddings.tolist()

        _BATCH = 500   # ChromaDB handles batches internally, but stay safe
        added  = 0

        for start in range(0, len(chunks), _BATCH):
            end = start + _BATCH
            self.collection.add(
                ids        = ids[start:end],
                embeddings = emb_list[start:end],
                documents  = documents[start:end],
                metadatas  = metadatas[start:end],
            )
            added += end - start if end <= len(chunks) else len(chunks) - start

        return added

    # ── Read ──────────────────────────────────────────────────────────────

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        score_threshold: float = 0.0,
        filter_doc_name: Optional[str] = None,
    ) -> List[SearchResult]:
        """
        Nearest-neighbour search.

        Parameters
        ----------
        query_embedding  : 1-D float32 array
        top_k            : number of results
        score_threshold  : minimum cosine similarity (0–1)
        filter_doc_name  : restrict search to a single document

        Returns
        -------
        List of (text, cosine_similarity, metadata_dict) sorted best-first.
        """
        total = self.collection.count()
        if total == 0:
            return []

        n_results = min(top_k, total)

        where = {"doc_name": {"$eq": filter_doc_name}} if filter_doc_name else None

        raw = self.collection.query(
            query_embeddings = [query_embedding.tolist()],
            n_results        = n_results,
            where            = where,
            include          = ["documents", "metadatas", "distances"],
        )

        docs      = raw["documents"][0]
        distances = raw["distances"][0]
        metas     = raw["metadatas"][0]

        # ChromaDB cosine space: distance = 1 − similarity
        results: List[SearchResult] = []
        for doc, dist, meta in zip(docs, distances, metas):
            sim = max(0.0, 1.0 - float(dist))
            if sim >= score_threshold:
                results.append((doc, sim, meta))

        return sorted(results, key=lambda x: x[1], reverse=True)

    # ── Existence / admin ─────────────────────────────────────────────────

    def document_exists(self, doc_id: str) -> bool:
        """True if any chunk with this doc_id is already stored."""
        result = self.collection.get(
            where   = {"doc_id": {"$eq": doc_id}},
            limit   = 1,
            include = [],
        )
        return len(result["ids"]) > 0

    def delete_document(self, doc_id: str) -> int:
        """Delete all chunks for doc_id. Returns number of chunks removed."""
        result = self.collection.get(
            where   = {"doc_id": {"$eq": doc_id}},
            include = [],
        )
        ids = result["ids"]
        if ids:
            self.collection.delete(ids=ids)
        return len(ids)

    def list_documents(self) -> List[Dict[str, Any]]:
        """Return one summary dict per unique document in the store."""
        all_meta = self.collection.get(include=["metadatas"])["metadatas"]
        seen: Dict[str, Dict] = {}
        for m in all_meta:
            did = m.get("doc_id", "")
            if did not in seen:
                seen[did] = {
                    "doc_id":      did,
                    "doc_name":    m.get("doc_name", ""),
                    "doc_type":    m.get("doc_type", ""),
                    "ingested_at": m.get("ingested_at", ""),
                    "crop":        m.get("crop", ""),
                    "disease":     m.get("disease", ""),
                    "topic_tags":  m.get("topic_tags", ""),
                    "organisation": m.get("organisation", ""),
                    "year":        m.get("year", 0),
                    "source_url":  m.get("source_url", ""),
                }
        return list(seen.values())

    def count(self) -> int:
        return self.collection.count()
