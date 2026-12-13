"""
local_embedder.py — Offline embedding using TF-IDF + Truncated SVD (LSA).

Use this when:
  • Internet is unavailable (no HuggingFace download)
  • You want zero external model dependency
  • Fast cold-start is important

Quality vs sentence-transformers:
  • TF-IDF/LSA is lexical (keyword overlap), not semantic
  • Good for factual retrieval over homogeneous corpora
  • Sentence-transformers is significantly better for paraphrase/semantic queries
  • Switch to Embedder (sentence-transformers) in production for best results

The vectoriser must be FIT on your corpus before it can embed queries.
Call fit_transform(corpus) once during ingestion; embed_query() then works.
"""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import List, Optional

import numpy as np


class LocalEmbedder:
    """
    Offline TF-IDF + SVD (LSA) embedder.

    Workflow
    --------
    embedder = LocalEmbedder(n_components=256)
    doc_embs = embedder.fit_transform(corpus_texts)   # during ingestion
    q_emb    = embedder.embed_query("What is overtime pay?")
    """

    def __init__(
        self,
        n_components: int = 256,      # embedding dimension (SVD rank)
        max_features: int = 30_000,   # TF-IDF vocabulary size
        persist_path: Optional[str] = None,  # save/load fitted vectoriser
    ):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.decomposition import TruncatedSVD
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import Normalizer

        self.n_components  = n_components
        self.persist_path  = persist_path
        self._dimension    = n_components

        self._pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(
                max_features   = max_features,
                ngram_range    = (1, 2),   # unigrams + bigrams
                sublinear_tf   = True,     # log TF scaling
                min_df         = 1,
                stop_words     = "english",
            )),
            ("svd",   TruncatedSVD(n_components=n_components, random_state=42)),
            ("norm",  Normalizer(norm="l2")),
        ])
        self._fitted = False

        # Load persisted vectoriser if available
        if persist_path and Path(persist_path).exists():
            self._load(persist_path)

    # ── Fit + embed ───────────────────────────────────────────────────────

    def fit_transform(self, texts: List[str]) -> np.ndarray:
        """
        Fit the TF-IDF/SVD pipeline on the corpus and return embeddings.
        Must be called before embed_query().

        Returns float32 ndarray of shape (N, n_components).
        """
        if not texts:
            return np.empty((0, self._dimension), dtype=np.float32)

        # Auto-cap SVD rank to (vocab_size - 1) to avoid sklearn error
        from sklearn.feature_extraction.text import TfidfVectorizer
        _counter = TfidfVectorizer(
            max_features=self._pipeline.named_steps["tfidf"].max_features,
            stop_words="english",
        )
        _counter.fit(texts)
        vocab_size = len(_counter.vocabulary_)
        safe_k = min(self.n_components, vocab_size - 1, len(texts) - 1)
        safe_k = max(safe_k, 1)

        if safe_k != self._pipeline.named_steps["svd"].n_components:
            self._pipeline.named_steps["svd"].set_params(n_components=safe_k)
            self._dimension = safe_k

        embs = self._pipeline.fit_transform(texts).astype(np.float32)
        self._fitted = True

        if self.persist_path:
            self._save(self.persist_path)

        return embs

    def embed_documents(self, texts: List[str]) -> np.ndarray:
        """
        Embed new documents using the already-fitted pipeline.
        Raises RuntimeError if fit_transform() was never called.
        """
        self._check_fitted()
        if not texts:
            return np.empty((0, self._dimension), dtype=np.float32)
        return self._pipeline.transform(texts).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """Embed a single query string. Returns shape (n_components,)."""
        self._check_fitted()
        return self._pipeline.transform([query]).astype(np.float32)[0]

    # ── Persistence ───────────────────────────────────────────────────────

    def _save(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            pickle.dump(self._pipeline, fh, protocol=pickle.HIGHEST_PROTOCOL)

    def _load(self, path: str) -> None:
        with open(path, "rb") as fh:
            self._pipeline = pickle.load(fh)
        self._fitted = True

    def _check_fitted(self) -> None:
        if not self._fitted:
            raise RuntimeError(
                "LocalEmbedder is not fitted. "
                "Call fit_transform(corpus_texts) before embedding queries."
            )

    @property
    def dimension(self) -> int:
        return self._dimension
