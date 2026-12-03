"""Phase 4 MRL Cosine Threshold & RRF Smoothing Constant (k) Calibration Helper."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from thalven.rag.retrieval import reciprocal_rank_fusion


@dataclass(frozen=True)
class CalibrationQuery:
    """Single evaluation query with ground-truth relevant doc IDs."""

    query_id: str
    relevant_doc_ids: frozenset[int]
    vector_ranked_ids: list[int]
    lexical_ranked_ids: list[int]


def recall_at_k(ranked_ids: Sequence[int], relevant: frozenset[int], k: int = 5) -> float:
    """Compute Recall@K for a ranked list of document IDs."""
    if not relevant:
        return 0.0
    hits = sum(1 for doc_id in ranked_ids[:k] if doc_id in relevant)
    return hits / len(relevant)


def calibrate_rrf_k(
    queries: list[CalibrationQuery],
    candidate_ks: Sequence[int] = (20, 40, 60, 80),
    top_n: int = 5,
) -> tuple[int, float]:
    """Grid-search RRF smoothing constant k maximizing mean Recall@top_n."""
    if not queries:
        return 60, 0.0

    best_k = 60
    best_score = -1.0
    for k in candidate_ks:
        scores = []
        for q in queries:
            fused = reciprocal_rank_fusion(q.vector_ranked_ids, q.lexical_ranked_ids, k=k)
            ranked = [doc_id for doc_id, _ in fused]
            scores.append(recall_at_k(ranked, q.relevant_doc_ids, k=top_n))
        mean_score = sum(scores) / len(scores)
        if mean_score > best_score:
            best_score = mean_score
            best_k = k
    return best_k, best_score
