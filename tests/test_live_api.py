"""Opt-in Gemini smoke check; the legacy embedding probe is isolated from the RAG index."""

from __future__ import annotations

import asyncio
import os
import re
import uuid

import pytest
from google import genai
from google.genai import types

from thalven.agent import build_handbook_runner
from thalven.auth.tokens import create_access_token
from thalven.settings import Settings


@pytest.mark.live_api
def test_live_gemini_embedding_and_guarded_adk_grounding() -> None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        pytest.skip("GEMINI_API_KEY is unset")

    client = genai.Client(api_key=api_key)
    legacy_probe = client.models.embed_content(
        model="gemini-embedding-001", contents="GitLab Handbook engineering review workflow",
    )
    assert legacy_probe.embeddings and legacy_probe.embeddings[0].values

    settings = Settings()
    secret = settings.jwt_secret_key.get_secret_value()
    assert len(secret) >= 32
    department = os.getenv("THALVEN_LIVE_DEPARTMENT", "Engineering")
    token = create_access_token(
        tenant_id=os.getenv("THALVEN_LIVE_TENANT", "gitlab-handbook"),
        user_id=f"live-api-{uuid.uuid4().hex[:10]}", role="employee", department=department,
        secret=secret,
    )
    user_id = f"live-api-{uuid.uuid4().hex[:10]}"
    runner = build_handbook_runner(token, secret)

    async def invoke(prompt: str) -> str:
        session_id = f"live-api-{uuid.uuid4().hex}"
        await runner.session_service.create_session(
            app_name="thalven_handbook", user_id=user_id, session_id=session_id,
        )
        events = []
        async for event in runner.run_async(
            user_id=user_id, session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
        ):
            content = getattr(event, "content", None)
            events.extend(part.text for part in getattr(content, "parts", []) or [] if getattr(part, "text", None))
        return "\n".join(events)

    grounded_query = os.getenv(
        "THALVEN_LIVE_GROUNDED_QUERY", "How are engineering handbook changes reviewed?",
    )
    grounded_answer = asyncio.run(invoke(grounded_query))
    assert re.search(r"\[[^|\]]+\s*\|\s*p\.\d+\s*\|\s*[^\]\s]+\]", grounded_answer), grounded_answer

    abstention = asyncio.run(invoke(
        "What is the exact weather forecast on Mars for next Tuesday?"
    ))
    assert "don't have enough information" in abstention.lower(), abstention
