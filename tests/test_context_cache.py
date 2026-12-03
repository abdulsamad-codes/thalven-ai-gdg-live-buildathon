"""Tests for Phase 5 context caching and session history compaction."""

from __future__ import annotations

from thalven.rag.context_cache import (
    build_system_cache_spec,
    update_session_summary_state,
)


def test_context_cache_spec_and_history_compaction() -> None:
    spec = build_system_cache_spec("You are Thalven AI.", ttl_seconds=1800)
    assert spec.model == "gemini-3.8-flash"
    assert spec.ttl_seconds == 1800

    turns = [{"role": "user" if i % 2 == 0 else "model", "text": f"Turn {i}"} for i in range(10)]
    state: dict[str, object] = {}
    recent = update_session_summary_state(state, turns, max_recent_turns=4)

    assert len(recent) == 4
    assert recent[0]["text"] == "Turn 6"
    assert "thalven_history_summary" in state
    assert "Turn 0" in str(state["thalven_history_summary"])
