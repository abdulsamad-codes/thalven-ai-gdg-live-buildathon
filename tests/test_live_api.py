"""Opt-in Gemini and live-server smoke checks for the current deterministic chat path."""

from __future__ import annotations

import re

import httpx
import pytest
from google import genai
from google.genai import types

from thalven.settings import Settings


@pytest.mark.live_api
def test_live_gemini_embedding_and_guarded_department_rag() -> None:
    settings = Settings()
    api_key = settings.gemini_api_key.get_secret_value().strip()
    if not api_key:
        pytest.skip("GEMINI_API_KEY is unset")

    # Confirm the configured embedding model and output dimension are usable.
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=30_000))
    try:
        embedding_probe = client.models.embed_content(
            model=settings.embedding_model,
            contents="GitLab Handbook engineering review workflow",
            config={"output_dimensionality": settings.embedding_dim},
        )
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.TimeoutException) as exc:
        client.close()
        pytest.skip(f"Gemini API is unreachable from this environment ({type(exc).__name__})")
    assert embedding_probe.embeddings
    assert len(embedding_probe.embeddings[0].values) == settings.embedding_dim
    client.close()

    base_url = "http://127.0.0.1:8080"
    try:
        httpx.get(f"{base_url}/health", timeout=2.0).raise_for_status()
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.TimeoutException) as exc:
        pytest.skip(f"Live Thalven service is unreachable ({type(exc).__name__})")

    with httpx.Client(base_url=base_url, timeout=45.0) as engineering:
        health = engineering.get("/health")
        assert health.status_code == 200 and health.json().get("status") == "ok"
        login = engineering.post("/api/auth/login", json={
            "email": "alex.eng@thalven.ai", "password": "Password123!",
        })
        assert login.status_code == 200
        assert engineering.get("/api/auth/me").json().get("department") == "Engineering"

        prompt_data = engineering.get("/api/quick-prompts").json()
        assert len(prompt_data.get("prompts", [])) >= 2
        question = prompt_data["prompts"][0]["question"]
        grounded = engineering.post("/api/chat", json={"message": question})
        assert grounded.status_code == 200
        answer = grounded.json()
        assert answer["retrieved_chunks"] > 0
        assert answer["abstained"] is False and answer["blocked"] is False
        assert len(answer["answer"]) > 40
        refs = re.findall(r"\[(S\d+)\]", answer["answer"])
        assert refs and all(ref in {citation["reference"] for citation in answer["citations"]} for ref in refs)
        assert answer["citations"] and all(item["department"] == "Engineering" for item in answer["citations"])

        finance_question = "What is GitLab's expense reimbursement and corporate credit card policy?"
        denied = engineering.post("/api/chat", json={"message": finance_question}).json()
        assert denied["retrieved_chunks"] == 0
        assert denied["abstained"] is True and denied["citations"] == []

    with httpx.Client(base_url=base_url, timeout=45.0) as finance:
        login = finance.post("/api/auth/login", json={
            "email": "sara.fin@thalven.ai", "password": "Password123!",
        })
        assert login.status_code == 200
        grounded_finance = finance.post("/api/chat", json={"message": finance_question})
        assert grounded_finance.status_code == 200
        finance_answer = grounded_finance.json()
        assert finance_answer["retrieved_chunks"] > 0 and finance_answer["abstained"] is False
        assert finance_answer["citations"]
        assert all(item["department"] == "Finance" for item in finance_answer["citations"])
