"""Context caching and session-history compaction helpers for Thalven AI (Phase 5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from thalven.config import ThalvenConfig, validate_model_id


@dataclass(frozen=True)
class ContextCacheSpec:
    """Specification for caching recurring Thalven AI system prompts & policy context."""

    model: str
    display_name: str
    system_instruction: str
    ttl_seconds: int = 3600

    def __post_init__(self) -> None:
        validate_model_id(self.model)
        if self.ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive.")


def build_system_cache_spec(
    system_instruction: str,
    config: ThalvenConfig | None = None,
    ttl_seconds: int = 3600,
) -> ContextCacheSpec:
    """Create a validated ContextCacheSpec for recurring orchestrator prompts."""
    cfg = config or ThalvenConfig()
    return ContextCacheSpec(
        model=cfg.orchestrator_model,
        display_name="thalven-ai-system-cache",
        system_instruction=system_instruction,
        ttl_seconds=ttl_seconds,
    )


def summarize_session_history(
    turns: list[dict[str, str]],
    max_recent_turns: int = 6,
) -> tuple[str, list[dict[str, str]]]:
    """Compact older conversation turns into a state summary to prevent token bloat."""
    if len(turns) <= max_recent_turns:
        return "", list(turns)

    older = turns[:-max_recent_turns]
    recent = list(turns[-max_recent_turns:])
    summary_lines = [
        f"- {t.get('role', 'user')}: {t.get('text', '')[:160].strip()}"
        for t in older
    ]
    summary = "Prior conversation summary:\n" + "\n".join(summary_lines)
    return summary, recent


def update_session_summary_state(
    state: dict[str, Any],
    turns: list[dict[str, str]],
    max_recent_turns: int = 6,
) -> list[dict[str, str]]:
    """Persist compacted history summary into ADK session state and return recent turns."""
    summary, recent = summarize_session_history(turns, max_recent_turns=max_recent_turns)
    if summary:
        state["thalven_history_summary"] = summary
    return recent
