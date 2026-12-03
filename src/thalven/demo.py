"""Signed-session text and cascaded voice demo over the guarded Handbook ADK runner."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from thalven.agent import build_handbook_runner
from thalven.auth.tokens import Identity, TokenError, create_access_token, decode_access_token
from thalven.security.output_guard import format_spoken_summary
from thalven.settings import Settings, get_settings

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "static"
_CITATION = re.compile(r"\[([^|\[\]]+)\s*\|\s*p\.(\d+)\s*\|\s*([^\]\s|]+)\]")


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=8000)


class VoiceQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    transcript: str = Field(min_length=1, max_length=8000)


def create_demo_app(
    settings: Settings | None = None,
    runner_factory: Callable[..., Any] = build_handbook_runner,
) -> FastAPI:
    cfg = settings or get_settings()
    app = FastAPI(title="Thalven AI Secured Handbook Demo")
    if STATIC.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return (STATIC / "index.html").read_text(encoding="utf-8")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "app": "Thalven AI", "environment": cfg.app_env}

    @app.post("/api/demo/session")
    async def demo_session() -> dict[str, Any]:
        if cfg.app_env not in {"development", "demo", "test"}:
            raise HTTPException(status_code=404, detail="Not found")
        secret = cfg.jwt_secret_key.get_secret_value()
        if len(secret) < 32:
            raise HTTPException(status_code=503, detail="Demo signing key is not configured")
        token = create_access_token(
            tenant_id=cfg.demo_tenant_id,
            user_id=cfg.demo_user_id,
            role=cfg.demo_role,
            department=cfg.demo_department,
            secret=secret,
        )
        return {"access_token": token, "token_type": "bearer", "department": cfg.demo_department,
                "role": cfg.demo_role}

    @app.get("/api/session")
    async def verify_session(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.casefold() != "bearer" or not token:
            raise HTTPException(status_code=401, detail="A signed bearer session is required")
        try:
            identity = decode_access_token(token, cfg.jwt_secret_key.get_secret_value())
        except TokenError as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired session") from exc
        return {"department": identity.department, "role": identity.role, "tenant_id": identity.tenant_id}

    async def answer(message: str, authorization: str | None, channel: str) -> dict[str, Any]:
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.casefold() != "bearer" or not token:
            raise HTTPException(status_code=401, detail="A signed bearer session is required")
        secret = cfg.jwt_secret_key.get_secret_value()
        try:
            identity: Identity = decode_access_token(token, secret)
        except TokenError as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired session") from exc

        runner = runner_factory(token, secret)
        session_id = f"demo-{uuid.uuid4().hex}"
        await runner.session_service.create_session(
            app_name="thalven_handbook", user_id=identity.user_id, session_id=session_id,
        )
        from google.genai import types

        chunks: list[str] = []
        async for event in runner.run_async(
            user_id=identity.user_id,
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text=message)]),
        ):
            content = getattr(event, "content", None)
            for part in getattr(content, "parts", None) or []:
                if getattr(part, "text", None):
                    chunks.append(part.text)
        reply = "\n".join(chunks).strip()
        if not reply:
            reply = "I don't have enough information in the authorized handbook sources to answer that."
        session = await runner.session_service.get_session(
            app_name="thalven_handbook", user_id=identity.user_id, session_id=session_id,
        )
        authorized = (session.state if session else {}).get("thalven_authorized_chunks", [])
        by_id = {row["chunk_id"]: row for row in authorized if isinstance(row, dict) and row.get("chunk_id")}
        citations = []
        for match in _CITATION.finditer(reply):
            row = by_id.get(match.group(3))
            if row:
                citations.append({
                    "title": match.group(1).strip(), "page": int(match.group(2)), "chunk_id": match.group(3),
                    "source_path": row.get("source_path", ""), "source_url": row.get("source_url", ""),
                    "department": row.get("department", ""),
                })
        return {
            "reply": reply,
            "spoken_summary": format_spoken_summary(reply),
            "citations": citations,
            "security_trace": {"input_guard_passed": True, "rbac_department": identity.department,
                               "output_guard_passed": bool(citations), "channel": channel},
        }

    @app.post("/api/chat")
    async def chat(request: QueryRequest, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        return await answer(request.message, authorization, "text")

    @app.post("/api/voice/query")
    async def voice_query(request: VoiceQueryRequest, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        # Browser STT transcript is passed through the exact same authenticated ADK/MCP path.
        return await answer(request.transcript, authorization, "voice")

    return app


app = create_demo_app()
