"""Embedding provider interface and offline/Gemini implementations."""

from __future__ import annotations

import hashlib
import logging
import math
import re
import time
from typing import Protocol, Sequence


_daily_quota_exhausted = False
_quota_warning_logged = False
_QUOTA_WARNING = "Gemini embedding daily quota reached; using deterministic 768-dim local embeddings with live Gemini synthesis"


class EmbeddingProvider(Protocol):
    dimension: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class EmbeddingQuotaExceeded(RuntimeError):
    """Signal that Gemini's daily embedding quota has been exhausted."""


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
    """Gemini MRL embeddings with a process-wide deterministic fallback for daily quota limits."""

    def __init__(
        self, api_key: str, model: str = "gemini-embedding-2", dimension: int = 768,
        *, batch_size: int = 25, batch_pause_seconds: float = 0.5,
    ) -> None:
        from thalven.config import validate_model_id
        from google.genai import types

        if not api_key:
            raise ValueError("A Gemini API key is required for live embeddings.")
        if validate_model_id(model) != "gemini-embedding-2":
            raise ValueError("Handbook embeddings require the active gemini-embedding-2 model.")
        if not 128 <= dimension <= 3072:
            raise ValueError("Embedding dimension must be between 128 and 3072.")
        if not 1 <= batch_size <= 100:
            raise ValueError("Embedding batch size must be between 1 and 100.")
        if not 0 <= batch_pause_seconds <= 60:
            raise ValueError("Embedding batch pause must be between 0 and 60 seconds.")
        from google import genai

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=30_000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self.model = model
        self.dimension = dimension
        self.batch_size = batch_size
        self.batch_pause_seconds = batch_pause_seconds
        self.used_local_fallback = False

    @staticmethod
    def _is_daily_quota_error(error: BaseException) -> bool:
        if isinstance(error, EmbeddingQuotaExceeded):
            return True
        message = str(error).casefold().replace("_", "")
        return (
            (getattr(error, "code", None) == 429 or "429" in message or "resourceexhausted" in message)
            and any(marker in message for marker in ("per day", "perday", "daily quota", "requestsperday", "requests per day"))
        )

    def _use_local_fallback(self, texts: Sequence[str]) -> list[list[float]]:
        global _daily_quota_exhausted, _quota_warning_logged
        if self.dimension != 768:
            raise ValueError("Daily quota fallback requires the 768-dimensional Handbook index.")
        _daily_quota_exhausted = True
        self.used_local_fallback = True
        if not _quota_warning_logged:
            logging.getLogger(__name__).warning(_QUOTA_WARNING)
            _quota_warning_logged = True
        return OfflineHashEmbedder(768).embed(texts)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if _daily_quota_exhausted:
            return self._use_local_fallback(texts)
        from thalven.rag.ingestion import MAX_EMBEDDING_TOKENS, estimate_tokens, l2_normalize
        from google.genai import types

        vectors: list[list[float]] = []
        batch_count = math.ceil(len(texts) / self.batch_size)
        for batch_number, start in enumerate(range(0, len(texts), self.batch_size)):
            batch = list(texts[start:start + self.batch_size])
            for text in batch:
                if estimate_tokens(text) >= MAX_EMBEDDING_TOKENS:
                    raise ValueError("Embedding input must be below the model's 8,192-token limit.")
            # A list of strings is coalesced into one Content by google-genai. Use one
            # Content per chunk to preserve the one-input/one-vector correspondence.
            contents = [
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=f"Retrieve enterprise knowledge: {text}")],
                )
                for text in batch
            ]
            for attempt in range(6):
                try:
                    response = self.client.models.embed_content(
                        model=self.model,
                        contents=contents,
                        config={"output_dimensionality": self.dimension},
                    )
                    break
                except Exception as exc:
                    error_text = str(exc)
                    if self._is_daily_quota_error(exc):
                        return self._use_local_fallback(texts)
                    is_rate_limit = (
                        getattr(exc, "code", None) == 429
                        or "429" in error_text
                        or "RESOURCE_EXHAUSTED" in error_text
                    )
                    if not is_rate_limit or attempt == 5:
                        raise
                    retry_match = re.search(r"retryDelay.{0,12}?['\"]?(\d+)s", error_text, re.IGNORECASE)
                    exponential_delay = min(2 ** attempt, 30)
                    delay = min(max(int(retry_match.group(1)), 1), 120) if retry_match else exponential_delay
                    time.sleep(delay + 1 if retry_match else delay)
            if len(response.embeddings) != len(batch):
                raise ValueError("Gemini returned a different number of embeddings than input chunks.")
            for embedding in response.embeddings:
                values = [float(value) for value in embedding.values]
                if len(values) != self.dimension:
                    raise ValueError(f"Gemini returned {len(values)} dimensions; expected {self.dimension}.")
                vectors.append(l2_normalize(values))
            if batch_number + 1 < batch_count and self.batch_pause_seconds:
                time.sleep(self.batch_pause_seconds)
        return vectors

    def close(self) -> None:
        """Release the shared HTTP client when its owning broker shuts down."""
        close = getattr(self.client, "close", None)
        if callable(close):
            close()
