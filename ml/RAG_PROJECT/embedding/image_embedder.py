"""CLIP-based image and text-to-image embeddings."""
from __future__ import annotations

from pathlib import Path
from typing import List

import numpy as np

from ..config import MultimodalConfig


class ImageEmbedder:
    """Lazy wrapper around a SentenceTransformers CLIP model."""

    def __init__(self, config: MultimodalConfig):
        self.cfg = config
        self._model = None

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            print(f"  Loading image embedding model '{self.cfg.image_embedding_model}'...")
            self._model = SentenceTransformer(
                self.cfg.image_embedding_model,
                device=self.cfg.image_embedding_device,
            )
            print("  Image embedding model ready")
        return self._model

    def embed_images(self, image_paths: List[str]) -> np.ndarray:
        if not image_paths:
            return np.empty((0, self.dimension), dtype=np.float32)

        from PIL import Image

        images = []
        for path in image_paths:
            with Image.open(Path(path)) as img:
                images.append(img.convert("RGB").copy())

        embeddings = self.model.encode(
            images,
            batch_size=self.cfg.image_batch_size,
            convert_to_numpy=True,
            show_progress_bar=len(images) > 16,
        ).astype(np.float32)
        return self._normalize(embeddings)

    def embed_query(self, query: str) -> np.ndarray:
        embedding = self.model.encode([query], convert_to_numpy=True).astype(np.float32)
        return self._normalize(embedding)[0]

    @property
    def dimension(self) -> int:
        sample = self.model.encode(["dimension probe"], convert_to_numpy=True)
        return int(sample.shape[-1])

    @staticmethod
    def _normalize(embeddings: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return embeddings / norms
