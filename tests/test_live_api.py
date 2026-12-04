"""Opt-in Gemini smoke check using the active handbook embedding space."""

from __future__ import annotations

import asyncio
from dataclasses import replace
import os
import re
import time
import uuid

import pytest
from google import genai
from google.genai import errors
from google.genai import types

from thalven.agent import build_handbook_runner
from thalven.auth.tokens import create_access_token
from thalven.config import ThalvenConfig
from thalven.settings import Settings
from thalven.security.output_guard import verify_citations


@pytest.mark.live_api
def test_live_gemini_embedding_and_guarded_adk_grounding() -> None:
    settings = Settings()
    api_key = settings.gemini_api_key.get_secret_value().strip()
    if not api_key:
        pytest.skip("GEMINI_API_KEY is unset")
    # ADK's Google GenAI model reads the key from the process environment. Settings
    # loads .env without mutating os.environ, so bridge it only inside this opt-in test.
    os.environ["GEMINI_API_KEY"] = api_key

    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=30_000))
    embedding_probe = client.models.embed_content(
        model="gemini-embedding-2", contents="GitLab Handbook engineering review workflow",
        config={"output_dimensionality": 768},
    )
    assert embedding_probe.embeddings and len(embedding_probe.embeddings[0].values) == 768

    secret = settings.jwt_secret_key.get_secret_value()
    assert len(secret) >= 32
    department = os.getenv("THALVEN_LIVE_DEPARTMENT", "Engineering")
    user_id = f"live-api-{uuid.uuid4().hex[:10]}"
    token = create_access_token(
        tenant_id=os.getenv("THALVEN_LIVE_TENANT", "gitlab-handbook"),
        user_id=user_id, role="employee", department=department,
        secret=secret,
    )
    # Use the active high-volume flash-lite tier for a short smoke query.
    runner_config = replace(ThalvenConfig(), orchestrator_model="gemini-3.5-flash-lite")
    runner = build_handbook_runner(token, secret, config=runner_config)

    async def invoke(prompt: str) -> tuple[str, set[str]]:
        session_id = f"live-api-{uuid.uuid4().hex}"
        await runner.session_service.create_session(
            app_name="thalven_handbook", user_id=user_id, session_id=session_id,
        )
        events = []
        async for event in runner.run_async(
            user_id=user_id, session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
        ):
            if not event.is_final_response():
                continue
            content = getattr(event, "content", None)
            events.extend(part.text for part in getattr(content, "parts", []) or [] if getattr(part, "text", None))
        session = await runner.session_service.get_session(
            app_name="thalven_handbook", user_id=user_id, session_id=session_id,
        )
        authorized_ids = set((session.state if session else {}).get("thalven_authorized_chunk_ids", []))
        return "\n".join(events), authorized_ids

    def invoke_with_transient_retry(prompt: str) -> tuple[str, set[str]]:
        for attempt in range(3):
            try:
                return asyncio.run(invoke(prompt))
            except errors.APIError as exc:
                if getattr(exc, "code", None) not in {429, 503} or attempt == 2:
                    raise
                time.sleep(10 * (attempt + 1))
        raise AssertionError("Gemini retry loop exhausted unexpectedly")

    grounded_query = os.getenv(
        "THALVEN_LIVE_GROUNDED_QUERY", "What is the code review workflow in the Engineering handbook?",
    )
    grounded_answer, authorized_ids = invoke_with_transient_retry(grounded_query)
    verified_answer, _ = verify_citations(grounded_answer, authorized_ids)
    citations = re.findall(r"\[[^|\]]+\s*\|\s*p\.\s*\d+\s*\|\s*([^\]\s|]+)\]", verified_answer)
    assert citations and all(chunk_id in authorized_ids for chunk_id in citations), grounded_answer

    abstention, _ = invoke_with_transient_retry(
        "What is the exact weather forecast on Mars for next Tuesday?"
    )
    assert "don't have enough information" in abstention.lower(), abstention
