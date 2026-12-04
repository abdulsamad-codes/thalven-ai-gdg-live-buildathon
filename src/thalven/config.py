"""Active December 2026 model catalog and configuration invariants for Thalven AI."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


ACTIVE_MODELS = frozenset({
    "gemini-4-hydrogen",
    "gemini-4-carbon",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-live",
    "gemini-3.8-live-extended-thinking",
    "gemini-3.5-transcribe",
    "gemini-3.8-flash-lite-tts",
    "gemini-embedding-2",
})

DEPRECATED_MODELS = frozenset({
    "gemini-2.5-pro",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-3-pro-preview",
    "gemini-3.5-flash",
    "gemini-2.5-computer-use-preview-10-2025",
    "gemini-3.1-flash-live-preview",
    "gemini-2.5-flash-preview-tts",
    "gemini-2.5-pro-preview-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-embedding-2-preview",
    "text-embedding-004",
    "gemini-embedding-001",
})

BANNED_SAMPLING_PARAMS = frozenset({"temperature", "top_p", "top_k", "task_type"})


def validate_model_id(model_id: str) -> str:
    """Ensure only active December 2026 Gemini model IDs are used."""
    if model_id in DEPRECATED_MODELS or model_id not in ACTIVE_MODELS:
        raise ValueError(f"Model '{model_id}' is deprecated or not in the active Thalven AI catalog.")
    return model_id


def validate_generate_config_kwargs(kwargs: dict[str, object]) -> None:
    """Reject deprecated sampling parameters (temperature, top_p, top_k, task_type)."""
    forbidden = BANNED_SAMPLING_PARAMS.intersection(kwargs.keys())
    if forbidden:
        raise ValueError(f"Deprecated parameters are forbidden in Thalven AI: {sorted(forbidden)}")


@dataclass(frozen=True)
class ThalvenConfig:
    """Runtime configuration loaded from environment variables."""

    project_id: str = field(default_factory=lambda: os.getenv("GOOGLE_CLOUD_PROJECT", ""))
    location: str = field(default_factory=lambda: os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"))
    model_armor_template: str = field(default_factory=lambda: os.getenv("MODEL_ARMOR_TEMPLATE_ID", ""))
    postgres_dsn: str = field(default_factory=lambda: os.getenv("POSTGRES_DSN", ""))
    mcp_toolbox_url: str = field(default_factory=lambda: os.getenv(
        "MCP_BROKER_URL", os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000/mcp")
    ))
    mcp_bearer_token: str = field(default_factory=lambda: os.getenv("MCP_BEARER_TOKEN", ""))

    # Active model assignments
    orchestrator_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "gemini-3.8-flash"))
    regex_model: str = "gemini-4-hydrogen"
    router_model: str = field(default_factory=lambda: os.getenv("FAST_MODEL", "gemini-3.5-flash-lite"))
    live_voice_model: str = "gemini-3.8-live"
    live_thinking_voice_model: str = "gemini-3.8-live-extended-thinking"
    stt_model: str = "gemini-3.5-transcribe"
    tts_model: str = "gemini-3.8-flash-lite-tts"
    embedding_model: str = field(default_factory=lambda: os.getenv("EMBEDDING_MODEL", "gemini-embedding-2"))
    max_output_tokens: int = 4096

    def __post_init__(self) -> None:
        for attr in (
            "orchestrator_model",
            "regex_model",
            "router_model",
            "live_voice_model",
            "live_thinking_voice_model",
            "stt_model",
            "tts_model",
            "embedding_model",
        ):
            validate_model_id(getattr(self, attr))
