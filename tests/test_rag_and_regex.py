"""Tests for model catalog currency, MRL ingestion, regex sandbox, and voice framing."""

from __future__ import annotations

import math

import pytest

from thalven.config import (
    ThalvenConfig,
    validate_generate_config_kwargs,
    validate_model_id,
)
from thalven.rag.ingestion import (
    MAX_EMBEDDING_TOKENS,
    build_embedding_content,
    chunk_text_token_aware,
    truncate_and_normalize_mrl,
)
from thalven.rag.retrieval import reciprocal_rank_fusion
from thalven.security.plugins import ModelArmorScreenPlugin
from thalven.tools.regex_sandbox import validate_regex
from thalven.voice.gateway import run_cascaded_turn_guardrail, validate_pcm_frame


def test_model_catalog_and_banned_params() -> None:
    cfg = ThalvenConfig()
    assert cfg.orchestrator_model == "gemini-3.8-flash"
    assert cfg.regex_model == "gemini-4-hydrogen"
    assert cfg.embedding_model == "gemini-embedding-2"

    for deprecated in ("gemini-2.5-pro", "gemini-2.5-flash", "text-embedding-004", "gemini-3.1-flash-live-preview"):
        with pytest.raises(ValueError):
            validate_model_id(deprecated)

    for param in ("temperature", "top_p", "top_k", "task_type"):
        with pytest.raises(ValueError):
            validate_generate_config_kwargs({param: 0.5})


def test_chunking_never_exceeds_embedding_limit_and_mrl_normalizes() -> None:
    long_text = " ".join(["thalven"] * 12000)
    chunks = chunk_text_token_aware(long_text, max_tokens=2000, overlap_tokens=100)
    assert len(chunks) > 1
    assert all(c.estimated_tokens < MAX_EMBEDDING_TOKENS for c in chunks)

    vec_3072 = [float((i % 7) + 1) for i in range(3072)]
    vec_768 = truncate_and_normalize_mrl(vec_3072, dims=768)
    assert len(vec_768) == 768
    norm = math.sqrt(sum(x * x for x in vec_768))
    assert math.isclose(norm, 1.0, rel_tol=1e-6)

    content = build_embedding_content("sample chunk")
    assert "task_type" not in content
    assert content["parts"][0]["text"].endswith("sample chunk")  # type: ignore[index]


def test_rrf_combines_vector_and_lexical_ranks() -> None:
    fused = reciprocal_rank_fusion(vector_ranked_ids=[10, 20, 30], lexical_ranked_ids=[20, 40, 10])
    top_ids = [doc_id for doc_id, _ in fused[:2]]
    assert set(top_ids) == {10, 20}


def test_validate_regex_and_redos_timeout() -> None:
    ok = validate_regex(r"^\d{6}(\d{4})$", ["1234563082", "abc"])
    assert ok["valid"] is True
    assert ok["results"][0]["matched"] is True
    assert ok["results"][0]["groups"] == ["3082"]
    assert ok["results"][1]["matched"] is False

    bad = validate_regex("[unclosed", ["test"])
    assert bad["valid"] is False
    assert "syntax error" in bad["error"].lower()

    # Catastrophic backtracking must time out cleanly rather than hanging
    redos = validate_regex(r"^(a+)+$", ["a" * 30 + "!"], timeout_seconds=1.0)
    assert redos["valid"] is False
    assert "nested quantifier" in redos["error"].lower() or "timed out" in redos["error"].lower()


def test_voice_pcm_and_cascaded_guardrail() -> None:
    assert validate_pcm_frame(b"\x00\x01\x02\x03") is True
    assert validate_pcm_frame(b"\x00\x01\x02") is False

    armor = ModelArmorScreenPlugin()
    res = run_cascaded_turn_guardrail("../../etc/passwd", armor)
    assert res["blocked"] is True
