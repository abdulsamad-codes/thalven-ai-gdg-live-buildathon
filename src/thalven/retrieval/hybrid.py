"""Hybrid local retrieval with tenant/RBAC filtering before either ranking path."""

from __future__ import annotations

import math
import sqlite3
from typing import Any

from thalven.auth.tokens import Identity
from thalven.db.sqlite import SQLiteRepository
from thalven.ingestion.embeddings import EmbeddingProvider


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def reciprocal_rank_fusion(
    vector_ranked_ids: list[str], lexical_ranked_ids: list[str], k: int = 60
) -> list[tuple[str, float]]:
    """Fuse vector and FTS rankings using RRF while counting each chunk once per list."""
    if k <= 0:
        raise ValueError("RRF smoothing constant k must be positive.")
    scores: dict[str, float] = {}
    for ranked in (vector_ranked_ids, lexical_ranked_ids):
        seen: set[str] = set()
        for rank, chunk_id in enumerate(ranked, 1):
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))


class HybridRetriever:
    """Searches an authorization-filtered SQLite candidate set using dense and FTS ranks."""

    def __init__(self, repository: SQLiteRepository, embedder: EmbeddingProvider, rrf_k: int = 60) -> None:
        self.repository = repository
        self.embedder = embedder
        self.rrf_k = rrf_k

    def search(self, query: str, identity: Identity, *, top_k: int = 5) -> list[dict[str, Any]]:
        if not query.strip() or not 1 <= top_k <= 50:
            return []
        # Authorization is applied by SQL before candidate rows are exposed for vector ranking.
        candidates = self.repository.authorized_candidate_chunks(identity, limit=1000)
        if not candidates:
            return []
        query_vec = self.embedder.embed([query])[0]
        scored = [(_cosine(query_vec, item["embedding"]), position, str(item["id"]))
                  for position, item in enumerate(candidates)]
        vector_ranked = [chunk_id for _, _, chunk_id in sorted(scored, key=lambda row: (-row[0], row[1], row[2]))]
        try:
            lexical = self.repository.query_authorized_chunks(query, identity, limit=1000)
        except sqlite3.OperationalError:
            # FTS5 tokenization failures must not discard valid, already-authorized dense candidates.
            lexical = []
        lexical_ranked = [str(item["id"]) for item in lexical]
        score_map = dict(reciprocal_rank_fusion(vector_ranked, lexical_ranked, k=self.rrf_k))
        candidate_map = {str(item["id"]): item for item in candidates}
        ordered = sorted(score_map, key=lambda cid: (-score_map[cid], cid))[:top_k]
        for cid in ordered:
            candidate_map[cid]["rrf_score"] = score_map[cid]
        return [candidate_map[cid] for cid in ordered]
