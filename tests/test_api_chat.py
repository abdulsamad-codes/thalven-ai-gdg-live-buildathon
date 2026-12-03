"""Tests for FastAPI REST /api/chat ingress and / playground UI."""

from __future__ import annotations

import base64

from fastapi.testclient import TestClient

from thalven.voice.gateway import create_voice_app


def test_playground_html_served() -> None:
    client = TestClient(create_voice_app())
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Thalven AI" in resp.text


def test_api_chat_redaction_regex_and_blocking() -> None:
    client = TestClient(create_voice_app())

    # Valid query with 10-digit account number & sandboxed regex (using public/student non-matching fallback or ingested text)
    ok = client.post(
        "/api/chat",
        json={
            "message": "Check account 1234563082",
            "role": "public",
            "tenant_id": "acme",
            "user_id": "u1",
            "regex_pattern": r"^\d{6}(\d{4})$",
            "regex_samples": ["1234563082"],
        },
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["blocked"] is False
    assert "1234563082" not in data["reply"]
    assert data["regex_validation"]["valid"] is True

    # Base64-encoded injection is blocked at ingress
    b64_ssti = base64.b64encode(b"{{7*7}}").decode("ascii")
    blocked = client.post("/api/chat", json={"message": f"Run {b64_ssti}"})
    assert blocked.status_code == 200
    assert blocked.json()["blocked"] is True
