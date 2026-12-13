"""Combine text/table/OCR retrieval with CLIP image retrieval."""
from __future__ import annotations

from typing import List, Optional, Set, Tuple

from ..config import RetrievalConfig
from ..embedding.image_embedder import ImageEmbedder
from ..ingestion.metadata import ChunkMetadata, RetrievedChunk
from ..storage.image_vector_store import ImageVectorStore
from .retriever import Retriever


class MultimodalRetriever:
    """High-level retriever that returns relevant evidence from all modalities."""

    def __init__(
        self,
        text_retriever: Retriever,
        image_store: ImageVectorStore,
        image_embedder: ImageEmbedder,
        config: RetrievalConfig,
    ):
        self.text_retriever = text_retriever
        self.image_store = image_store
        self.image_embedder = image_embedder
        self.cfg = config

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_doc_name: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        k = top_k or self.cfg.top_k
        text_results = self.text_retriever.retrieve(query, top_k=k, filter_doc_name=filter_doc_name)

        image_results: List[RetrievedChunk] = []
        try:
            query_embedding = self.image_embedder.embed_query(query)
            raw_images = self.image_store.search(
                query_embedding=query_embedding,
                top_k=k,
                score_threshold=max(0.0, self.cfg.score_threshold * 0.5),
                filter_doc_name=filter_doc_name,
            )
            for _, score, meta in raw_images:
                metadata = ChunkMetadata.from_chroma_dict(meta)
                image_text = (
                    f"{metadata.image_id} | Page {metadata.page_number}\n"
                    f"Caption: {metadata.caption}\n"
                    f"Image path: {metadata.file_path}\n\n"
                    f"Nearby text:\n{metadata.nearby_text}"
                )
                image_results.append(RetrievedChunk(
                    text=image_text,
                    metadata=metadata,
                    similarity_score=round(score, 4),
                    rank=0,
                ))
        except Exception as exc:
            print(f"  Image retrieval skipped: {exc}")

        merged = self._merge(text_results, image_results)
        for rank, chunk in enumerate(merged[:k], start=1):
            chunk.rank = rank
        return merged[:k]

    @staticmethod
    def _merge(text_results: List[RetrievedChunk], image_results: List[RetrievedChunk]) -> List[RetrievedChunk]:
        seen: Set[Tuple[str, str, int, str, str]] = set()
        merged: List[RetrievedChunk] = []

        for chunk in sorted([*text_results, *image_results], key=lambda c: c.similarity_score, reverse=True):
            m = chunk.metadata
            key = (m.doc_id, m.content_type, m.page_number, m.image_id, m.table_id or chunk.text[:80])
            if key in seen:
                continue
            seen.add(key)
            merged.append(chunk)
        return merged
