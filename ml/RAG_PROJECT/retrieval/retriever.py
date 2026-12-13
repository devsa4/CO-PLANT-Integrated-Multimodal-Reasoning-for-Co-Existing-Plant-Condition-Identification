"""
retriever.py — Semantic retrieval with Maximal Marginal Relevance (MMR).

Why MMR?
--------
Pure top-K retrieval returns the K *most similar* chunks, which often means
five near-identical paragraphs from the same page. MMR trades a little
similarity for diversity — you get the most relevant chunk, THEN the next
chunk that is both relevant AND different from what was already selected.

This is controlled by mmr_lambda (RetrievalConfig):
  • 1.0 → pure relevance  (same as top-K)
  • 0.7 → recommended default: mostly relevance with some diversity
  • 0.0 → pure diversity
"""
from __future__ import annotations

from typing import List, Optional

import numpy as np

from ..config import RetrievalConfig
from ..embedding.embedder import Embedder
from ..ingestion.metadata import ChunkMetadata, RetrievedChunk
from ..storage.vector_store import ChromaVectorStore, SearchResult


# ─── MMR algorithm ────────────────────────────────────────────────────────────

def _mmr_select(
    candidates: List[SearchResult],
    candidate_embeddings: np.ndarray,
    top_k: int,
    lambda_param: float,
) -> List[SearchResult]:
    """
    Greedy MMR selection.

    Parameters
    ----------
    candidates           : raw search results (text, score, meta)
    candidate_embeddings : (N, dim) embeddings of the candidates
    top_k                : how many to select
    lambda_param         : trade-off (see module docstring)
    """
    if len(candidates) <= top_k:
        return candidates

    selected_indices: List[int] = []
    remaining = list(range(len(candidates)))

    while len(selected_indices) < top_k and remaining:
        if not selected_indices:
            # First pick: highest similarity to query
            best_idx = max(remaining, key=lambda i: candidates[i][1])
        else:
            sel_embs = candidate_embeddings[selected_indices]   # (S, dim)

            best_idx, best_score = None, float("-inf")
            for i in remaining:
                relevance        = candidates[i][1]
                # cosine sims to already-selected chunks (already-normalised)
                sims_to_selected = float(np.max(candidate_embeddings[i] @ sel_embs.T))
                mmr_score        = (
                    lambda_param * relevance
                    - (1.0 - lambda_param) * sims_to_selected
                )
                if mmr_score > best_score:
                    best_score = mmr_score
                    best_idx   = i

        selected_indices.append(best_idx)
        remaining.remove(best_idx)

    return [candidates[i] for i in selected_indices]


# ─── Retriever ────────────────────────────────────────────────────────────────

class Retriever:
    """
    High-level retrieval interface.

    Usage
    -----
    chunks = retriever.retrieve("What is the refund policy?")
    """

    def __init__(
        self,
        vector_store: ChromaVectorStore,
        embedder: Embedder,
        config: RetrievalConfig,
    ):
        self.store    = vector_store
        self.embedder = embedder
        self.cfg      = config

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_doc_name: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        """
        End-to-end retrieval: embed → search → MMR → annotate.

        Parameters
        ----------
        query           : the user's natural-language question
        top_k           : override config.top_k if provided
        filter_doc_name : restrict results to a single document

        Returns
        -------
        List of RetrievedChunk sorted by final score (best first).
        """
        k = top_k or self.cfg.top_k

        # ── 1. Embed query ─────────────────────────────────────────────────
        query_emb = self.embedder.embed_query(query)

        # ── 2. Over-fetch from vector store ────────────────────────────────
        fetch_k  = k * self.cfg.fetch_k_multiplier if self.cfg.use_mmr else k
        raw      = self.store.search(
            query_embedding  = query_emb,
            top_k            = fetch_k,
            score_threshold  = self.cfg.score_threshold,
            filter_doc_name  = filter_doc_name,
        )

        if not raw:
            return []

        # ── 3. MMR reranking (if enabled) ──────────────────────────────────
        if self.cfg.use_mmr and len(raw) > k:
            candidate_texts = [r[0] for r in raw]
            cand_embs       = self.embedder.embed_documents(candidate_texts)
            raw             = _mmr_select(raw, cand_embs, k, self.cfg.mmr_lambda)
        else:
            raw = raw[:k]

        # ── 4. Build RetrievedChunk objects ────────────────────────────────
        results: List[RetrievedChunk] = []
        for rank, (text, score, meta_dict) in enumerate(raw, start=1):
            metadata = ChunkMetadata.from_chroma_dict(meta_dict)
            results.append(RetrievedChunk(
                text             = text,
                metadata         = metadata,
                similarity_score = round(score, 4),
                rank             = rank,
            ))

        return results
