"""Gemini Embedding 2 worker with token-count guard, Batch API support, and MRL normalization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from thalven.config import ThalvenConfig, validate_model_id
from thalven.rag.ingestion import (
    MAX_EMBEDDING_TOKENS,
    DocumentChunk,
    build_embedding_content,
    chunk_text_token_aware,
    extract_pdf_markdown,
    truncate_and_normalize_mrl,
)


class GenAIClientProtocol(Protocol):
    """Minimal protocol for google.genai.Client embedding and token counting."""

    @property
    def models(self) -> Any: ...


@dataclass(frozen=True)
class EmbeddedChunk:
    """A document chunk paired with 768-d (Stage 1) and 3,072-d (Stage 2) MRL vectors."""

    chunk_index: int
    content: str
    embedding_768: list[float]
    embedding_3072: list[float]
    token_count: int


class ThalvenEmbedder:
    """Multimodal & text embedder using gemini-embedding-2 without deprecated task_type."""

    def __init__(
        self,
        client: GenAIClientProtocol | None = None,
        config: ThalvenConfig | None = None,
    ) -> None:
        self._config = config or ThalvenConfig()
        validate_model_id(self._config.embedding_model)
        self._client = client

    def count_tokens(self, text: str) -> int:
        """Count tokens via Gemini API before embedding to prevent silent >8,192 truncation."""
        if self._client is None:
            from thalven.rag.ingestion import estimate_tokens

            return estimate_tokens(text)
        resp = self._client.models.count_tokens(
            model=self._config.embedding_model,
            contents=text,
        )
        return int(getattr(resp, "total_tokens", 0))

    def embed_chunk(
        self,
        chunk: DocumentChunk,
        instruction: str = "Retrieve enterprise knowledge:",
    ) -> EmbeddedChunk:
        """Embed a single chunk at 3,072-d and derive defensively L2-normalized 768-d MRL vector."""
        if chunk.estimated_tokens > MAX_EMBEDDING_TOKENS:
            raise ValueError(
                f"Chunk {chunk.chunk_index} has {chunk.estimated_tokens} tokens (max {MAX_EMBEDDING_TOKENS})."
            )
        if self._client is None:
            raise RuntimeError("GenAI client is required for live embedding calls.")

        from google.genai import types

        content_payload = build_embedding_content(chunk.text, instruction=instruction)
        resp = self._client.models.embed_content(
            model=self._config.embedding_model,
            contents=content_payload["parts"][0]["text"],  # type: ignore[index]
            config=types.EmbedContentConfig(output_dimensionality=3072),
        )
        vec_3072 = [float(x) for x in resp.embeddings[0].values]
        vec_768 = truncate_and_normalize_mrl(vec_3072, dims=768)
        return EmbeddedChunk(
            chunk_index=chunk.chunk_index,
            content=chunk.text,
            embedding_768=vec_768,
            embedding_3072=vec_3072,
            token_count=chunk.estimated_tokens,
        )

    def prepare_batch_jsonl_requests(
        self,
        chunks: list[DocumentChunk],
        instruction: str = "Retrieve enterprise knowledge:",
    ) -> list[dict[str, Any]]:
        """Build Batch API JSONL request payloads (50% cost discount) for bulk corpus indexing."""
        requests: list[dict[str, Any]] = []
        for chunk in chunks:
            if chunk.estimated_tokens > MAX_EMBEDDING_TOKENS:
                raise ValueError(f"Chunk {chunk.chunk_index} exceeds {MAX_EMBEDDING_TOKENS} tokens.")
            content = build_embedding_content(chunk.text, instruction=instruction)
            requests.append({
                "key": f"chunk-{chunk.chunk_index}",
                "request": {
                    "model": f"models/{self._config.embedding_model}",
                    "content": content,
                    "outputDimensionality": 3072,
                },
            })
        return requests

    def ingest_pdf_to_chunks(self, pdf_path: str) -> list[DocumentChunk]:
        """Parse a PDF via PyMuPDF4LLM and split into token-safe chunks."""
        markdown = extract_pdf_markdown(pdf_path)
        return chunk_text_token_aware(markdown)
