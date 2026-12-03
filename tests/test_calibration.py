"""Tests for Phase 4 MRL/RRF calibration helper."""

from __future__ import annotations

from scripts.calibrate_mrl_rrf import CalibrationQuery, calibrate_rrf_k, recall_at_k


def test_recall_at_k_and_rrf_calibration() -> None:
    assert recall_at_k([1, 2, 3, 4, 5], frozenset({2, 5, 9}), k=5) == 2 / 3

    queries = [
        CalibrationQuery(
            query_id="q1",
            relevant_doc_ids=frozenset({10, 20}),
            vector_ranked_ids=[10, 30, 40, 20],
            lexical_ranked_ids=[20, 50, 10],
        ),
        CalibrationQuery(
            query_id="q2",
            relevant_doc_ids=frozenset({7}),
            vector_ranked_ids=[8, 7, 9],
            lexical_ranked_ids=[7, 1, 2],
        ),
    ]
    best_k, best_score = calibrate_rrf_k(queries, candidate_ks=(20, 40, 60), top_n=3)
    assert best_k in (20, 40, 60)
    assert best_score == 1.0
