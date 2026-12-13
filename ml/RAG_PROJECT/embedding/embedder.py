"""
embedder.py — Local sentence-transformer embeddings (free, runs on CPU/GPU).

Model choice
------------
BAAI/bge-small-en-v1.5   → default — 384 dims, state-of-art retrieval quality
all-MiniLM-L6-v2         → lighter, slightly lower quality
all-mpnet-base-v2        → 768 dims, highest quality, slower

BGE models use a special query prefix for asymmetric retrieval (document vs
query embeddings), which is handled automatically here.
"""
from __future__ import annotations

from typing import List

import numpy as np

from ..config import EmbeddingConfig


class Embedder:
    """
    Lazy-loading wrapper around SentenceTransformer.
    The model is downloaded once from Hugging Face and cached locally (~90 MB).
    """

    # BGE models perform better with a task prefix on *queries* (not documents)
    _BGE_QUERY_PREFIX = (
        "Represent this sentence for searching relevant passages: "
    )

    def __init__(self, config: EmbeddingConfig):
        self.cfg = config
        self._model = None   # loaded on first use

    # ── Lazy model load ───────────────────────────────────────────────────

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            print(f"  ⏳ Loading embedding model '{self.cfg.model_name}'…")
            self._model = SentenceTransformer(
                self.cfg.model_name,
                device=self.cfg.device,
            )
            print(f"  ✅ Model ready — dim={self._model.get_sentence_embedding_dimension()}")
        return self._model

    # ── Public API ────────────────────────────────────────────────────────

    def embed_documents(self, texts: List[str]) -> np.ndarray:
        """
        Embed a list of document chunks.
        Returns float32 ndarray of shape (N, dim).
        """
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        return self.model.encode(
            texts,
            batch_size          = self.cfg.batch_size,
            normalize_embeddings= self.cfg.normalize_embeddings,
            show_progress_bar   = len(texts) > 32,
            convert_to_numpy    = True,
        ).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """
        Embed a single user query.
        BGE models get a special prefix; all others pass through unchanged.
        Returns float32 ndarray of shape (dim,).
        """
        if "bge" in self.cfg.model_name.lower():
            query = self._BGE_QUERY_PREFIX + query

        result = self.model.encode(
            [query],
            normalize_embeddings= self.cfg.normalize_embeddings,
            convert_to_numpy    = True,
        )
        return result[0].astype(np.float32)

    @property
    def dimension(self) -> int:
        return self.model.get_sentence_embedding_dimension()
