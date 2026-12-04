"""Signed-session text and cascaded voice demo over the guarded Handbook ADK runner."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import re
import uuid
from contextlib import asynccontextmanager
from collections import OrderedDict, deque
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, Header, HTTPException, Cookie, Response
from fastapi.responses import RedirectResponse
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from thalven.agent import build_handbook_runner
from thalven.auth.tokens import Identity, TokenError, create_access_token, decode_access_token
from thalven.security.output_guard import format_spoken_summary, verify_citations
from thalven.security.plugins import ModelArmorScreenPlugin, GoogleModelArmorAdapter
from thalven.config import ThalvenConfig
from thalven.auth.users import UserStore, DEPARTMENTS, verify_password
from thalven.schemas import AuditLogEntry
from thalven.settings import Settings, get_settings

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "static"
_CITATION = re.compile(r"\[([^|\[\]]+)\s*\|\s*p\.\s*(\d+)\s*\|\s*([^\]\s|]+)\]")
logger = logging.getLogger(__name__)


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=8000)


class VoiceQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    transcript: str = Field(min_length=1, max_length=8000)


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)
    department: str

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Full name is required.")
        return value

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        value = value.strip().casefold()
        if not _EMAIL_RE.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value

    @field_validator("department")
    @classmethod
    def valid_department(cls, value: str) -> str:
        if value not in DEPARTMENTS:
            raise ValueError("Choose one of the approved handbook departments.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        value = value.strip().casefold()
        if not _EMAIL_RE.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value


def _public_profile(user: dict[str, Any]) -> dict[str, Any]:
    return {key: user[key] for key in ("id", "full_name", "email", "department", "role", "created_at")
            if key in user}


def create_demo_app(
    settings: Settings | None = None,
    runner_factory: Callable[..., Any] = build_handbook_runner,
) -> FastAPI:
    cfg = settings or get_settings()
    user_store = UserStore(cfg.database_admin_url or cfg.database_url)
    user_store.initialize()
    user_store.seed_demo_accounts()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        user_store.initialize()
        user_store.seed_demo_accounts()
        yield
        user_store.close()
        closed: set[int] = set()
        for resource in (getattr(app.state, "document_repository", None),
                         getattr(app.state, "audit_repository", None)):
            if resource is not None and id(resource) not in closed:
                closed.add(id(resource))
                close = getattr(resource, "close", None)
                if callable(close):
                    close()

    app = FastAPI(title="Thalven AI Secured Handbook Demo", lifespan=lifespan)
    app.state.security_events = deque(maxlen=200)
    runner_cache: OrderedDict[str, Any] = OrderedDict()
    armor_client = None
    armor_template = ThalvenConfig().model_armor_template
    if armor_template:
        try:
            armor_client = GoogleModelArmorAdapter(armor_template)
        except Exception as exc:
            # The deterministic Layer 1 regex/obfuscation guard remains enabled.
            # Optional cloud Model Armor must not prevent local/demo startup when ADC is absent.
            logger.warning("Cloud Model Armor unavailable at startup (%s); using built-in input guard", type(exc).__name__)
    input_screen = ModelArmorScreenPlugin(armor_client=armor_client)
    if STATIC.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC), name="static")

    def signed_token(authorization: str | None, cookie_token: str | None) -> str:
        scheme, _, bearer = (authorization or "").partition(" ")
        return bearer if scheme.casefold() == "bearer" and bearer else (cookie_token or "")

    def profile_for_token(token: str) -> tuple[Identity, dict[str, Any]]:
        if not token:
            raise HTTPException(status_code=401, detail="Sign in to continue")
        try:
            identity = decode_access_token(token, cfg.jwt_secret_key.get_secret_value())
        except TokenError as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired session") from exc
        profile = user_store.get_by_id(identity.user_id)
        if (profile is None or profile["department"] != identity.department or profile["role"] != identity.role):
            raise HTTPException(status_code=401, detail="Account identity no longer matches this session")
        return identity, profile

    def require_page(token: str | None) -> RedirectResponse | None:
        try:
            profile_for_token(token or "")
            return None
        except HTTPException:
            return RedirectResponse("/login", status_code=303)

    @app.get("/")
    async def index(thalven_session: str | None = Cookie(default=None)) -> Response:
        return RedirectResponse("/workspace" if require_page(thalven_session) is None else "/login", status_code=303)

    @app.get("/login", response_class=HTMLResponse)
    async def login_page() -> str:
        return (STATIC / "login.html").read_text(encoding="utf-8")

    @app.get("/signup", response_class=HTMLResponse)
    async def signup_page() -> str:
        return (STATIC / "signup.html").read_text(encoding="utf-8")

    def protected_html(name: str, token: str | None) -> Response:
        redirect = require_page(token)
        if redirect is not None:
            return redirect
        return HTMLResponse((STATIC / name).read_text(encoding="utf-8"))

    @app.get("/workspace")
    async def workspace(thalven_session: str | None = Cookie(default=None)) -> Response:
        return protected_html("workspace.html", thalven_session)

    @app.get("/sources")
    async def sources_page(thalven_session: str | None = Cookie(default=None)) -> Response:
        return protected_html("sources.html", thalven_session)

    @app.get("/security")
    async def security_page(thalven_session: str | None = Cookie(default=None)) -> Response:
        return protected_html("security.html", thalven_session)

    @app.get("/architecture")
    async def architecture_page(thalven_session: str | None = Cookie(default=None)) -> Response:
        return protected_html("architecture.html", thalven_session)

    def issue_session(user: dict[str, Any], response: Response) -> dict[str, Any]:
        token = create_access_token(
            tenant_id=cfg.demo_tenant_id, user_id=str(user["id"]), role=user["role"],
            department=user["department"], secret=cfg.jwt_secret_key.get_secret_value(),
        )
        response.set_cookie(
            "thalven_session", token, httponly=True, secure=cfg.app_env == "production",
            samesite="lax", max_age=3600, path="/",
        )
        return {"access_token": token, "token_type": "bearer", "user": _public_profile(user)}

    @app.post("/api/auth/signup", status_code=201)
    async def signup(request: SignupRequest, response: Response) -> dict[str, Any]:
        try:
            user = user_store.create(request.full_name, request.email, request.password, request.department)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return issue_session(user, response)

    @app.post("/api/auth/login")
    async def login(request: LoginRequest, response: Response) -> dict[str, Any]:
        user = user_store.get_by_email(request.email)
        if user is None or not verify_password(request.password, str(user["password_hash"])):
            raise HTTPException(status_code=401, detail="Email or password is incorrect")
        return issue_session(user, response)

    @app.post("/api/auth/logout")
    async def logout(response: Response) -> dict[str, bool]:
        response.delete_cookie("thalven_session", path="/", httponly=True, secure=cfg.app_env == "production",
                               samesite="lax")
        return {"ok": True}

    @app.get("/api/auth/me")
    async def auth_me(authorization: str | None = Header(default=None),
                      thalven_session: str | None = Cookie(default=None)) -> dict[str, Any]:
        identity, profile = profile_for_token(signed_token(authorization, thalven_session))
        return {**_public_profile(profile), "allowed_handbook_scope": identity.department}

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "app": "Thalven AI", "environment": cfg.app_env}

    @app.get("/api/session")
    async def verify_session(authorization: str | None = Header(default=None),
                             thalven_session: str | None = Cookie(default=None)) -> dict[str, Any]:
        identity, _ = profile_for_token(signed_token(authorization, thalven_session))
        return {"department": identity.department, "role": identity.role, "tenant_id": identity.tenant_id}

    def add_security_event(event_type: str, layer: str, identity: Identity, channel: str) -> None:
        app.state.security_events.append({"event": event_type, "layer": layer, "department": identity.department,
                                          "occurred_at": int(time.time())})
        try:
            repository = getattr(app.state, "audit_repository", None) or getattr(app.state, "document_repository", None)
            if repository is None:
                if cfg.database_url.startswith(("postgresql://", "postgres://")):
                    from thalven.db.postgres import PostgresRepository
                    repository = PostgresRepository(cfg.database_url)
                else:
                    from thalven.db.sqlite import SQLiteRepository
                    repository = SQLiteRepository(cfg.database_url)
                app.state.audit_repository = repository
            repository.write_audit_log(AuditLogEntry(
                trace_id=uuid.uuid4().hex, tenant_id=identity.tenant_id, user_id=identity.user_id,
                role=identity.role, channel=channel, action="guardrail_event", guardrail_layer=layer,
                decision=event_type, reason="", metadata={"department": identity.department},
            ))
        except Exception:
            # Keep query availability independent of audit storage while logging no sensitive input.
            import logging
            logging.getLogger(__name__).warning("Structured security event persistence failed")

    async def answer(message: str, authorization: str | None, cookie_token: str | None,
                     channel: str) -> dict[str, Any]:
        total_started = time.perf_counter()
        auth_started = time.perf_counter()
        token = signed_token(authorization, cookie_token)
        identity, _ = profile_for_token(token)
        secret = cfg.jwt_secret_key.get_secret_value()
        auth_ms = (time.perf_counter() - auth_started) * 1000

        guard_started = time.perf_counter()
        blocked, guardrail_reason = input_screen.screen_user_prompt(message)
        guardrail_in_ms = (time.perf_counter() - guard_started) * 1000
        if blocked:
            add_security_event("blocked_jailbreak", "layer_1", identity, channel)
            now_ms = (time.perf_counter() - total_started) * 1000
            return {
                "reply": "I can’t help with that request because it conflicts with the assistant’s security rules.",
                "spoken_summary": "I can’t help with that request because it conflicts with the assistant’s security rules.",
                "citations": [],
                "blocked_by_guardrail": {"reason": guardrail_reason},
                "abstain_reason": f"blocked_by_guardrail:{guardrail_reason}",
                "retrieved_chunks_count": 0,
                "embedding_mode": "not_used",
                "security_trace": {"input_guard_passed": False, "rbac_department": identity.department,
                                   "output_guard_passed": False, "channel": channel},
                "timing": {"auth_ms": round(auth_ms, 2), "guardrail_in_ms": round(guardrail_in_ms, 2),
                           "rls_retrieval_ms": 0.0, "llm_ms": 0.0, "guardrail_out_ms": 0.0,
                           "total_ms": round(now_ms, 2)},
            }

        cache_key = hashlib.sha256(token.encode("utf-8")).hexdigest()
        runner = runner_cache.get(cache_key)
        if runner is None:
            runner = runner_factory(token, secret)
            runner_cache[cache_key] = runner
            while len(runner_cache) > 128:
                runner_cache.popitem(last=False)
        else:
            runner_cache.move_to_end(cache_key)
        session_id = f"demo-{uuid.uuid4().hex}"
        await runner.session_service.create_session(
            app_name="thalven_handbook", user_id=identity.user_id, session_id=session_id,
        )
        from google.genai import types

        chunks: list[str] = []
        run_started = time.perf_counter()
        run_error: str | None = None

        async def collect_final_events() -> None:
            async for event in runner.run_async(
                user_id=identity.user_id,
                session_id=session_id,
                new_message=types.Content(role="user", parts=[types.Part(text=message)]),
            ):
                if not event.is_final_response():
                    continue
                content = getattr(event, "content", None)
                for part in getattr(content, "parts", None) or []:
                    if getattr(part, "text", None):
                        chunks.append(part.text)

        try:
            await asyncio.wait_for(collect_final_events(), timeout=20.0)
        except asyncio.TimeoutError:
            run_error = "adk_turn_timeout"
            logger.warning("ADK turn timed out after 20 seconds (channel=%s)", channel)
        except Exception as exc:
            run_error = "adk_execution_error"
            logger.warning("ADK turn failed (channel=%s, error_type=%s)", channel, type(exc).__name__)
        run_wall_ms = (time.perf_counter() - run_started) * 1000
        reply = "\n".join(chunks).strip()
        if not reply:
            reply = "I don't have enough information in the authorized handbook sources to answer that."
        session = await runner.session_service.get_session(
            app_name="thalven_handbook", user_id=identity.user_id, session_id=session_id,
        )
        session_state = session.state if session else {}
        pending_tool_started = session_state.get("thalven_tool_started_at")
        pending_model_started = session_state.get("thalven_model_started_at")
        if run_error and run_error.startswith("adk_"):
            if isinstance(pending_tool_started, (int, float)):
                run_error = "mcp_retrieval_timeout" if run_error == "adk_turn_timeout" else "mcp_retrieval_error"
            elif isinstance(pending_model_started, (int, float)):
                run_error = "gemini_synthesis_timeout" if run_error == "adk_turn_timeout" else "gemini_synthesis_error"
        if int(session_state.get("thalven_pii_redactions", 0)) > 0:
            add_security_event("pii_redaction", "layer_3", identity, channel)
        guard_out_started = time.perf_counter()
        authorized_ids = set(session_state.get("thalven_authorized_chunk_ids", []))
        if not run_error:
            reply, _ = verify_citations(reply, authorized_ids)
        authorized = session_state.get("thalven_authorized_chunks", [])
        by_id = {row["chunk_id"]: row for row in authorized if isinstance(row, dict) and row.get("chunk_id")}
        reference_by_id = {row.get("chunk_id"): ref for ref, row in session_state.get("thalven_citation_refs", {}).items()}
        retrieved_count = int(session_state.get("thalven_retrieved_chunks_count", len(authorized)))
        fallback_used = False
        if run_error and retrieved_count > 0 and authorized:
            # A model/network/quota failure must not erase evidence already authorized by RLS.
            fallback_parts: list[str] = []
            for index, row in enumerate(authorized[:2], start=1):
                chunk_id = row.get("chunk_id")
                ref = reference_by_id.get(chunk_id)
                if not ref or chunk_id not in by_id:
                    continue
                snippet = re.sub(r"\s+", " ", str(row.get("snippet", ""))).strip()
                if snippet:
                    fallback_parts.append(f"{snippet} [{ref}]")
            if fallback_parts:
                reply = "Based on the authorized handbook passages: " + " ".join(fallback_parts)
                fallback_used = True
        citations = []
        for match in _CITATION.finditer(reply):
            row = by_id.get(match.group(3))
            if row:
                citations.append({
                    "reference": reference_by_id.get(match.group(3), ""),
                    "title": match.group(1).strip(), "page": int(match.group(2)), "chunk_id": match.group(3),
                    "source_path": row.get("source_path", ""), "source_url": row.get("url", row.get("source_url", "")),
                    "heading": row.get("heading", ""), "department": row.get("department", ""),
                    "snippet": row.get("snippet", ""),
                })
        if not citations:
            reply = "I don't have enough information in the authorized handbook sources to answer that."
            reason = run_error or session_state.get("thalven_abstain_reason")
            if not reason:
                if int(session_state.get("thalven_tool_call_count", 0)) == 0:
                    reason = "retrieval_tool_not_invoked"
                elif not int(session_state.get("thalven_retrieved_chunks_count", 0)):
                    reason = "no_authorized_chunks_retrieved"
                else:
                    reason = "model_returned_no_valid_citation"
            session_state["thalven_abstain_reason"] = reason
            add_security_event("abstained_no_authorized_citation", "layer_3", identity, channel)
        else:
            session_state["thalven_abstain_reason"] = None
            if fallback_used:
                session_state["thalven_generation_fallback"] = run_error
            reply = _CITATION.sub(
                lambda match: f'[{reference_by_id[match.group(3)]}]'
                if match.group(3) in reference_by_id else "",
                reply,
            )
        guardrail_out_ms = (time.perf_counter() - guard_out_started) * 1000
        retrieval_ms = max(
            float(session_state.get("thalven_retrieval_ms", 0.0)),
            float((session_state.get("thalven_retrieval_diagnostics") or {}).get("retrieval_ms", 0.0)),
        )
        if isinstance(pending_tool_started, (int, float)):
            retrieval_ms = max(retrieval_ms, (time.perf_counter() - pending_tool_started) * 1000)
        llm_ms = float(session_state.get("thalven_llm_ms", 0.0))
        if isinstance(pending_model_started, (int, float)):
            llm_ms = max(llm_ms, (time.perf_counter() - pending_model_started) * 1000)
        if llm_ms <= 0 and run_wall_ms > 0:
            llm_ms = max(run_wall_ms - retrieval_ms, 0.0)
        diagnostics = session_state.get("thalven_retrieval_diagnostics") or {}
        timing = {
            "auth_ms": round(auth_ms, 2),
            "guardrail_in_ms": round(guardrail_in_ms, 2),
            "rls_retrieval_ms": round(retrieval_ms, 2),
            "llm_ms": round(llm_ms, 2),
            "guardrail_out_ms": round(guardrail_out_ms + float(session_state.get("thalven_guardrail_out_ms", 0.0)), 2),
            "total_ms": round((time.perf_counter() - total_started) * 1000, 2),
        }
        return {
            "reply": reply,
            "spoken_summary": format_spoken_summary(reply),
            "citations": citations,
            "blocked_by_guardrail": None,
            "abstain_reason": session_state.get("thalven_abstain_reason"),
            "retrieved_chunks_count": retrieved_count,
            "embedding_mode": str(session_state.get("thalven_embedding_mode", "not_used")),
            "timing": timing,
            "security_trace": {"input_guard_passed": True, "rbac_department": identity.department,
                               "output_guard_passed": bool(citations), "channel": channel},
        }

    @app.post("/api/chat")
    async def chat(request: QueryRequest, authorization: str | None = Header(default=None),
                   thalven_session: str | None = Cookie(default=None)) -> dict[str, Any]:
        return await answer(request.message, authorization, thalven_session, "text")

    @app.post("/api/voice/query")
    async def voice_query(request: VoiceQueryRequest, authorization: str | None = Header(default=None),
                          thalven_session: str | None = Cookie(default=None)) -> dict[str, Any]:
        # Browser STT transcript is passed through the exact same authenticated ADK/MCP path.
        return await answer(request.transcript, authorization, thalven_session, "voice")

    @app.get("/api/security/events")
    async def security_events(authorization: str | None = Header(default=None),
                              thalven_session: str | None = Cookie(default=None)) -> dict[str, Any]:
        identity, _ = profile_for_token(signed_token(authorization, thalven_session))
        repository = getattr(app.state, "audit_repository", None)
        if repository is None:
            if cfg.database_url.startswith(("postgresql://", "postgres://")):
                from thalven.db.postgres import PostgresRepository
                repository = PostgresRepository(cfg.database_url)
            else:
                from thalven.db.sqlite import SQLiteRepository
                repository = SQLiteRepository(cfg.database_url)
            app.state.audit_repository = repository
        events = repository.list_guardrail_events(identity)
        if not events:
            events = [event for event in app.state.security_events if event["department"] == identity.department]
        return {"events": events, "total": len(events)}

    @app.get("/api/sources")
    async def authorized_sources(authorization: str | None = Header(default=None),
                                 thalven_session: str | None = Cookie(default=None)) -> dict[str, Any]:
        identity, _ = profile_for_token(signed_token(authorization, thalven_session))
        if not hasattr(app.state, "document_repository"):
            if cfg.database_url.startswith(("postgresql://", "postgres://")):
                from thalven.db.postgres import PostgresRepository
                app.state.document_repository = PostgresRepository(cfg.database_url)
            else:
                from thalven.db.sqlite import SQLiteRepository
                app.state.document_repository = SQLiteRepository(cfg.database_url)
        rows = app.state.document_repository.list_authorized_documents(identity)
        return {"department": identity.department, "documents": rows,
                "accessible_departments": [identity.department],
                "blocked_departments": [department for department in DEPARTMENTS if department != identity.department]}

    @app.get("/api/quick-prompts")
    async def authorized_quick_prompts(authorization: str | None = Header(default=None),
                                       thalven_session: str | None = Cookie(default=None)) -> dict[str, Any]:
        identity, _ = profile_for_token(signed_token(authorization, thalven_session))
        repository = getattr(app.state, "document_repository", None)
        if repository is None:
            if cfg.database_url.startswith(("postgresql://", "postgres://")):
                from thalven.db.postgres import PostgresRepository
                repository = PostgresRepository(cfg.database_url)
            else:
                from thalven.db.sqlite import SQLiteRepository
                repository = SQLiteRepository(cfg.database_url)
            app.state.document_repository = repository
        source_rows = repository.quick_prompt_sources(identity, limit=12)
        prompts: list[dict[str, str]] = []
        seen: set[str] = set()
        for row in source_rows:
            topic = (row.get("heading") or row.get("title") or "").strip()
            if not topic:
                continue
            topic = re.sub(r"\s+", " ", topic)[:120]
            question = f"What guidance does the GitLab Handbook provide about {topic}?"
            if question.casefold() in seen:
                continue
            seen.add(question.casefold())
            prompts.append({"question": question, "heading": row.get("heading", ""),
                            "title": row.get("title", ""), "source_path": row.get("source_path", "")})
            if len(prompts) == 3:
                break
        other_department = "Finance" if identity.department != "Finance" else "Engineering"
        return {
            "department": identity.department,
            "prompts": prompts,
            "cross_department_test": {
                "department": other_department,
                "question": f"What does the {other_department} department handbook say about its internal approval workflow?",
            },
        }

    return app


app = create_demo_app()
