"""GPU-free PDF extraction, token-aware chunking (<8,192 tokens), and MRL vector helpers."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

MAX_EMBEDDING_TOKENS = 8192
DEFAULT_CHUNK_TOKEN_LIMIT = 7200  # Safe margin below 8,192 hard cap
DEFAULT_OVERLAP_TOKENS = 256


@dataclass(frozen=True)
class DocumentChunk:
    """A token-bounded document chunk ready for gemini-embedding-2."""

    chunk_index: int
    text: str
    estimated_tokens: int


def estimate_tokens(text: str) -> int:
    """Conservative token estimator (~3 chars/token) to prevent silent >8,192 truncation."""
    if not text:
        return 0
    return max(len(text.split()), (len(text) + 2) // 3)


def extract_pdf_markdown(pdf_path: str | Path) -> str:
    """Extract layout-preserving Markdown from a PDF without GPU hardware via PyMuPDF4LLM."""
    import pymupdf4llm

    return pymupdf4llm.to_markdown(str(pdf_path))


def chunk_text_token_aware(
    text: str,
    max_tokens: int = DEFAULT_CHUNK_TOKEN_LIMIT,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
    token_counter: Callable[[str], int] = estimate_tokens,
) -> list[DocumentChunk]:
    """Split text into overlapping chunks strictly below gemini-embedding-2's 8,192-token cap."""
    if max_tokens >= MAX_EMBEDDING_TOKENS:
        raise ValueError(f"max_tokens must be < {MAX_EMBEDDING_TOKENS} to prevent silent truncation.")
    if overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be smaller than max_tokens.")
    if not text.strip():
        return []

    words = text.split()
    chunks: list[DocumentChunk] = []
    start = 0
    idx = 0

    while start < len(words):
        end = min(len(words), start + max_tokens)
        candidate = " ".join(words[start:end])
        while end > start + 1 and token_counter(candidate) > max_tokens:
            # Shrink proportionally when words have high character/token density
            excess_ratio = max_tokens / max(token_counter(candidate), 1)
            new_len = max(1, int((end - start) * excess_ratio * 0.9))
            end = start + new_len
            candidate = " ".join(words[start:end])

        tokens = token_counter(candidate)
        chunks.append(DocumentChunk(chunk_index=idx, text=candidate, estimated_tokens=tokens))
        idx += 1

        if end >= len(words):
            break
        step = max(1, (end - start) - overlap_tokens)
        start += step

    return chunks


def l2_normalize(vector: Sequence[float]) -> list[float]:
    """Defensively L2-normalize MRL vectors (required for dimensions < 3,072)."""
    norm = math.sqrt(sum(float(x) * float(x) for x in vector))
    if norm == 0.0:
        return [0.0 for _ in vector]
    return [float(x) / norm for x in vector]


def truncate_and_normalize_mrl(vec_3072: Sequence[float], dims: int = 768) -> list[float]:
    """Truncate a 3,072-d Matryoshka vector to `dims` and L2-normalize in Python."""
    if dims <= 0 or dims > len(vec_3072):
        raise ValueError(f"Invalid MRL target dimension {dims} for vector length {len(vec_3072)}.")
    if dims == len(vec_3072):
        return list(float(x) for x in vec_3072)
    return l2_normalize(vec_3072[:dims])


def build_embedding_content(text: str, instruction: str = "Retrieve enterprise knowledge:") -> dict[str, object]:
    """Wrap each chunk in its own Content object with task instruction prepended (no task_type)."""
    combined = f"{instruction.strip()} {text}".strip()
    return {"parts": [{"text": combined}]}
