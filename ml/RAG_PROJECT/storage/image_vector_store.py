"""ChromaDB store for CLIP image embeddings."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..config import VectorStoreConfig
from ..ingestion.multimodal import ImageAsset


ImageSearchResult = Tuple[str, float, Dict[str, Any]]


class ImageVectorStore:
    """Persistent image vector collection kept separate from text embeddings."""

    def __init__(self, config: VectorStoreConfig):
        self.cfg = config
        self._client = None
        self._collection = None

    @property
    def collection(self):
        if self._collection is None:
            import chromadb
            from chromadb.config import Settings

            self._client = chromadb.PersistentClient(
                path=self.cfg.persist_dir,
                settings=Settings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name=self.cfg.image_collection_name,
                metadata={"hnsw:space": self.cfg.distance_metric},
            )
            print(
                f"  ChromaDB ready - image collection "
                f"'{self.cfg.image_collection_name}' ({self._collection.count()} images)"
            )
        return self._collection

    def add_images(self, doc_info: Dict[str, Any], images: List[ImageAsset], embeddings: np.ndarray) -> int:
        if not images:
            return 0

        ids = [str(uuid.uuid4()) for _ in images]
        documents = [
            f"{img.image_id}\nCaption: {img.caption}\nNearby text: {img.nearby_text}\nPath: {img.file_path}"
            for img in images
        ]
        metadatas = [
            {
                "doc_id": doc_info["doc_id"],
                "doc_name": doc_info["doc_name"],
                "doc_path": doc_info["doc_path"],
                "doc_type": doc_info["doc_type"],
                "page_number": img.page_number,
                "page_total": doc_info.get("total_pages", 0),
                "content_type": "image",
                "image_id": img.image_id,
                "caption": img.caption,
                "file_path": img.file_path,
                "nearby_text": img.nearby_text,
                "section_heading": img.section_heading,
                "bbox": img.bbox,
                "extraction_method": "clip",
            }
            for img in images
        ]

        self.collection.add(
            ids=ids,
            embeddings=embeddings.tolist(),
            documents=documents,
            metadatas=metadatas,
        )
        return len(images)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        score_threshold: float = 0.0,
        filter_doc_name: Optional[str] = None,
    ) -> List[ImageSearchResult]:
        total = self.collection.count()
        if total == 0:
            return []

        where = {"doc_name": {"$eq": filter_doc_name}} if filter_doc_name else None
        raw = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=min(top_k, total),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        results: List[ImageSearchResult] = []
        for doc, dist, meta in zip(raw["documents"][0], raw["distances"][0], raw["metadatas"][0]):
            sim = max(0.0, 1.0 - float(dist))
            if sim >= score_threshold:
                results.append((doc, sim, meta))
        return sorted(results, key=lambda item: item[1], reverse=True)

    def delete_document(self, doc_id: str) -> int:
        result = self.collection.get(where={"doc_id": {"$eq": doc_id}}, include=[])
        ids = result["ids"]
        if ids:
            self.collection.delete(ids=ids)
        return len(ids)

    def count(self) -> int:
        return self.collection.count()
