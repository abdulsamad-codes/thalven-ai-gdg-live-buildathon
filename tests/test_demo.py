"""Secure interactive demo tests for text and browser-transcribed voice turns."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient
from pydantic import SecretStr

from thalven.auth.tokens import create_access_token
from thalven.demo import create_demo_app
from thalven.settings import Settings


@dataclass
class FakeSession:
    state: dict[str, Any]


class FakeSessionService:
    def __init__(self) -> None:
        self.sessions: dict[str, FakeSession] = {}

    async def create_session(self, *, app_name: str, user_id: str, session_id: str) -> FakeSession:
        session = FakeSession({
            "thalven_authorized_chunks": [{
                "chunk_id": "eng:chunk:1", "source_path": "handbook/engineering/index.md",
                "source_url": "https://handbook.gitlab.com/handbook/engineering/", "department": "Engineering",
            }],
        })
        self.sessions[session_id] = session
        return session

    async def get_session(self, *, app_name: str, user_id: str, session_id: str) -> FakeSession:
        return self.sessions[session_id]


class FakeRunner:
    def __init__(self) -> None:
        self.session_service = FakeSessionService()

    async def run_async(self, **kwargs: Any):
        yield SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(
            text="Use the team handbook [Engineering | p.1 | eng:chunk:1].",
        )]))


def _settings() -> Settings:
    return Settings(
        app_env="test", jwt_secret_key=SecretStr("a" * 40), demo_tenant_id="tenant-a",
        demo_user_id="eng-user", demo_department="Engineering", demo_role="employee",
    )


def test_demo_text_and_voice_use_same_signed_runner_and_show_verified_sources() -> None:
    runners: list[FakeRunner] = []

    def factory(token: str, secret: str) -> FakeRunner:
        assert secret == "a" * 40
        assert token
        runner = FakeRunner()
        runners.append(runner)
        return runner

    client = TestClient(create_demo_app(_settings(), factory))
    session = client.post("/api/demo/session").json()
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    text_response = client.post("/api/chat", headers=headers, json={"message": "engineering reviews"})
    voice_response = client.post("/api/voice/query", headers=headers, json={"transcript": "engineering reviews"})

    assert text_response.status_code == voice_response.status_code == 200
    assert text_response.json()["citations"][0]["source_url"].endswith("engineering/")
    assert text_response.json()["security_trace"]["channel"] == "text"
    assert voice_response.json()["security_trace"]["channel"] == "voice"
    assert len(runners) == 2
    assert client.post("/api/chat", headers=headers, json={"message": "hi", "department": "Finance"}).status_code == 422


def test_demo_requires_signed_identity_for_chat_and_voice() -> None:
    client = TestClient(create_demo_app(_settings(), lambda *_: FakeRunner()))
    assert client.post("/api/chat", json={"message": "hello"}).status_code == 401
    assert client.post("/api/voice/query", json={"transcript": "hello"}).status_code == 401


def test_demo_session_identity_is_server_configured_not_request_supplied() -> None:
    client = TestClient(create_demo_app(_settings(), lambda *_: FakeRunner()))
    response = client.post("/api/demo/session", json={"department": "Finance", "role": "admin"})
    assert response.status_code == 200
    session = response.json()
    from thalven.auth.tokens import decode_access_token

    identity = decode_access_token(session["access_token"], "a" * 40)
    assert identity.department == "Engineering"
    assert identity.role == "employee"


def test_session_verification_accepts_only_signed_bearer_claims() -> None:
    client = TestClient(create_demo_app(_settings(), lambda *_: FakeRunner()))
    finance = create_access_token(
        tenant_id="tenant-a", user_id="finance-user", role="employee", department="Finance",
        secret="a" * 40,
    )
    assert client.get("/api/session", headers={"Authorization": f"Bearer {finance}"}).json() == {
        "department": "Finance", "role": "employee", "tenant_id": "tenant-a",
    }
    assert client.get("/api/session", headers={"Authorization": "Bearer forged"}).status_code == 401

