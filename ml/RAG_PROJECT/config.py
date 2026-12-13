"""
config.py — Central configuration for the RAG service.
All tuneable parameters live here; nothing is hardcoded elsewhere.
"""
from __future__ import annotations
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


# ─── Embedding ────────────────────────────────────────────────────────────────

@dataclass
class EmbeddingConfig:
    # BAAI/bge-small-en-v1.5: best quality/speed tradeoff at 384 dims (free, local)
    # Alternatives: "all-MiniLM-L6-v2" (lighter), "all-mpnet-base-v2" (768 dims, slower)
    model_name: str = "BAAI/bge-small-en-v1.5"
    device: str = "cpu"          # set "cuda" if GPU is available
    batch_size: int = 64
    normalize_embeddings: bool = True  # required for cosine similarity

    # Set backend="local" to use offline TF-IDF+SVD (no internet / model download).
    # Set backend="sentence-transformers" for production semantic quality.
    backend: str = "sentence-transformers"   # "sentence-transformers" | "local"

    # Local embedder settings (only used when backend="local")
    local_n_components: int = 256    # SVD rank / embedding dimension
    local_persist_path: str = "./chroma_db/local_embedder.pkl"  # save fitted vectoriser


# ─── Chunking ─────────────────────────────────────────────────────────────────

@dataclass
class ChunkingConfig:
    chunk_size: int = 512        # max characters per chunk
    chunk_overlap: int = 128     # characters of overlap between consecutive chunks
    min_chunk_size: int = 60     # discard chunks smaller than this
    # Separators tried in order (coarse → fine)
    separators: List[str] = field(
        default_factory=lambda: ["\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " "]
    )


# ─── Vector Store ─────────────────────────────────────────────────────────────

@dataclass
class VectorStoreConfig:
    # Anchor persistence to this package so ingestion and API runs share a store
    # even when launched from different working directories.
    persist_dir: str = str(Path(__file__).resolve().parent / "chroma_db")
    # Keep the plant-health corpus in a fresh collection separate from older
    # exploratory/soil embeddings in the same Chroma persistence directory.
    collection_name: str = "plantvillage_healthcards"
    distance_metric: str = "cosine"   # "cosine" (recommended) or "l2"
    # Directory where extracted figure PNGs are saved (relative to cwd)
    figures_dir: str = "./extracted_figures"


# ─── LLM ──────────────────────────────────────────────────────────────────────

@dataclass
class LLMConfig:
    # provider: "groq" | "openrouter" | "ollama"
    # Groq is the default: it uses gpt-oss-120b over the internet and requires no model download.
    provider: str = "groq"

    model: str = "openai/gpt-oss-120b"
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    openrouter_model: str = "openai/gpt-oss-120b"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # Ollama local models (requires `ollama pull <model>`):
    ollama_model: str = "gpt-oss:120b"
    ollama_base_url: str = "http://localhost:11434"

    # Generation params
    max_tokens: int = 1024
    temperature: float = 0.1     # low = more factual, less creative

    # API key — reads GROQ_API_KEY env var if not provided here
    _api_key: Optional[str] = field(default=None, repr=False)

    def get_api_key(self) -> str:
        if self._api_key:
            return self._api_key
        if self.provider == "openrouter":
            return os.getenv("OPENROUTER_API_KEY", "")
        return os.getenv("GROQ_API_KEY", "")


# ─── Retrieval ────────────────────────────────────────────────────────────────

@dataclass
class RetrievalConfig:
    top_k: int = 5                 # final number of chunks returned to LLM
    fetch_k_multiplier: int = 3    # over-fetch this × top_k for MMR
    use_mmr: bool = True           # Maximal Marginal Relevance reranking
    mmr_lambda: float = 0.7        # 1.0 = pure relevance, 0.0 = pure diversity
    score_threshold: float = 0.25  # drop chunks below this cosine similarity


# ─── Root Config ──────────────────────────────────────────────────────────────

@dataclass
class RAGConfig:
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    vector_store: VectorStoreConfig = field(default_factory=VectorStoreConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
