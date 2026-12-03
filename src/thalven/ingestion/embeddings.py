"""Embedding provider interface and offline/Gemini implementations."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol, Sequence


class EmbeddingProvider(Protocol):
    dimension: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class OfflineHashEmbedder:
    """Stable deterministic 768-d signed hashing embedder for offline use and tests."""

    def __init__(self, dimension: int = 768) -> None:
        if not 128 <= dimension <= 3072:
            raise ValueError("Embedding dimension must be between 128 and 3072.")
        self.dimension = dimension

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self.dimension
            for token in re.findall(r"[\w-]+", text.lower(), flags=re.UNICODE):
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                slot = int.from_bytes(digest[:4], "big") % self.dimension
                vector[slot] += 1.0 if digest[4] & 1 else -1.0
            norm = math.sqrt(sum(value * value for value in vector))
            vectors.append([value / norm for value in vector] if norm else vector)
        return vectors


class GeminiEmbeddingProvider:
    """Official google-genai embedding client configured with an explicit MRL dimension."""

    def __init__(self, api_key: str, model: str = "gemini-embedding-2", dimension: int = 768) -> None:
        if not api_key:
            raise ValueError("A Gemini API key is required for live embeddings.")
        if not 128 <= dimension <= 3072:
            raise ValueError("Embedding dimension must be between 128 and 3072.")
        from google import genai

        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.dimension = dimension

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            response = self.client.models.embed_content(
                model=self.model,
                contents=f"Retrieve enterprise knowledge: {text}",
                config={"output_dimensionality": self.dimension},
            )
            vectors.append([float(value) for value in response.embeddings[0].values])
        return vectors
