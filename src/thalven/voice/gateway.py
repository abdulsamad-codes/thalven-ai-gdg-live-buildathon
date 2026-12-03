"""Dual-path voice gateway: Low-latency Live WebSocket (16/24 kHz PCM) & Guardrailed Cascaded STT/TTS."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import time
import uuid
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from thalven.config import ThalvenConfig
from thalven.rag.local_store import VALID_ROLES, LocalRBACStore
from thalven.security.context_guard import build_fenced_context
from thalven.security.output_guard import format_spoken_summary, verify_citations
from thalven.security.plugins import ModelArmorScreenPlugin
from thalven.telemetry import traced_span
from thalven.tools.regex_sandbox import extract_structured_entities, validate_regex

LIVE_INPUT_MIME = "audio/pcm;rate=16000"
LIVE_INPUT_SAMPLE_RATE = 16000
LIVE_OUTPUT_SAMPLE_RATE = 24000


@dataclass(frozen=True)
class LiveVoiceSessionConfig:
    """Configuration for gemini-3.8-live bidirectional WebSocket audio."""

    model: str = "gemini-3.8-live"
    input_mime_type: str = LIVE_INPUT_MIME
    input_sample_rate_hz: int = LIVE_INPUT_SAMPLE_RATE
    output_sample_rate_hz: int = LIVE_OUTPUT_SAMPLE_RATE
    tool_behavior: str = "NON_BLOCKING"
    prefix_padding_ms: int = 200
    silence_duration_ms: int = 500


def validate_pcm_frame(frame: bytes, sample_width_bytes: int = 2) -> bool:
    """Verify raw little-endian 16-bit PCM frame alignment."""
    return len(frame) > 0 and (len(frame) % sample_width_bytes == 0)


def run_cascaded_turn_guardrail(
    transcript: str,
    armor_plugin: ModelArmorScreenPlugin,
) -> dict[str, Any]:
    """Enforce synchronous Model Armor screening on transcribed text before LLM/TTS."""
    blocked, reason = armor_plugin.screen_user_prompt(transcript)
    if blocked:
        return {"blocked": True, "reason": reason, "screened_text": ""}
    return {"blocked": False, "reason": "", "screened_text": transcript}


class ChatRequest(BaseModel):
    """REST ingress payload for Thalven AI text & regex queries."""

    message: str = Field(..., min_length=1, max_length=8000)
    role: str = Field(default="student", min_length=1, max_length=32)
    tenant_id: str = Field(default="default-tenant", min_length=1, max_length=64)
    user_id: str = Field(default="demo-user", min_length=1, max_length=64)
    regex_pattern: str | None = Field(default=None, max_length=512)
    regex_samples: list[str] = Field(default_factory=list)


_REPO_ROOT = Path(__file__).resolve().parents[3]
_STATIC_DIR = _REPO_ROOT / "static"
_SAMPLE_DOCS_DIR = _REPO_ROOT / "sample_docs"
_MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def create_voice_app(
    config: ThalvenConfig | None = None,
    armor_plugin: ModelArmorScreenPlugin | None = None,
    store: LocalRBACStore | None = None,
) -> FastAPI:
    """Create the FastAPI ingress & voice gateway for Thalven AI."""
    cfg = config or ThalvenConfig()
    armor = armor_plugin or ModelArmorScreenPlugin()
    rbac_store = store or LocalRBACStore()
    if _SAMPLE_DOCS_DIR.exists():
        rbac_store.seed_sample_docs(_SAMPLE_DOCS_DIR)

    app = FastAPI(title="Thalven AI Voice & Ingress Gateway")
    if _STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def playground() -> str:
        index_path = _STATIC_DIR / "index.html"
        if index_path.exists():
            return index_path.read_text(encoding="utf-8")
        return "<h1>Thalven AI</h1>"

    @app.get("/api/documents")
    async def list_documents(role: str = "student") -> dict[str, Any]:
        if role not in VALID_ROLES:
            raise HTTPException(status_code=400, detail=f"Invalid role '{role}'.")
        return {"role": role, "documents": rbac_store.list_documents(role)}

    @app.post("/api/ingest")
    async def ingest_document(
        file: UploadFile = File(...),
        allowed_roles: str = Form("student,faculty,admin"),
    ) -> dict[str, Any]:
        filename = Path(file.filename or "upload.txt").name
        ext = Path(filename).suffix.lower()
        if ext not in {".md", ".txt", ".pdf"}:
            raise HTTPException(status_code=400, detail="Only .md, .txt, and .pdf files are allowed.")
        raw_bytes = await file.read()
        if len(raw_bytes) > _MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")

        if ext == ".pdf":
            import tempfile
            from thalven.rag.ingestion import extract_pdf_markdown

            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                tmp.write(raw_bytes)
                tmp_path = tmp.name
            text = extract_pdf_markdown(tmp_path)
            Path(tmp_path).unlink(missing_ok=True)
        else:
            text = raw_bytes.decode("utf-8", errors="replace")

        roles = [r.strip() for r in allowed_roles.split(",") if r.strip() in VALID_ROLES] or ["public"]
        doc_id = f"doc_{uuid.uuid4().hex[:8]}"
        count = rbac_store.ingest_text(
            doc_id=doc_id,
            title=filename,
            content=text,
            allowed_roles=roles,
            source_name=filename,
        )
        return {"doc_id": doc_id, "title": filename, "allowed_roles": roles, "chunks_indexed": count}

    @app.post("/api/voice/transcribe")
    async def transcribe_audio(file: UploadFile = File(...)) -> dict[str, Any]:
        filename = Path(file.filename or "audio.webm").name
        ext = Path(filename).suffix.lower()
        if ext not in {".webm", ".wav", ".mp3", ".ogg"}:
            raise HTTPException(status_code=400, detail="Supported audio formats: webm, wav, mp3, ogg.")
        data = await file.read()
        if len(data) > _MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Audio exceeds 10 MB limit.")
        return {
            "model": cfg.stt_model,
            "bytes_received": len(data),
            "transcript": "",
            "note": "Use browser SpeechRecognition or configure Gemini API credentials for live STT.",
        }

    @app.get("/api/audit")
    async def get_audit(limit: int = 50) -> dict[str, Any]:
        return {"logs": rbac_store.get_audit_logs(limit=limit)}

    @app.post("/api/chat")
    async def chat(req: ChatRequest) -> dict[str, Any]:
        t0 = time.perf_counter()
        request_id = f"req_{uuid.uuid4().hex[:12]}"
        if req.role not in VALID_ROLES:
            raise HTTPException(status_code=400, detail=f"Invalid role '{req.role}'.")

        with traced_span("thalven.api.chat", tenant_id=req.tenant_id, user_id=req.user_id):
            blocked, reason = armor.screen_user_prompt(req.message)
            if blocked:
                latency_ms = round((time.perf_counter() - t0) * 1000, 2)
                trace = {
                    "request_id": request_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "role": req.role,
                    "input_guard_passed": False,
                    "retrieved_chunk_ids": [],
                    "blocked_injection_chunks": [],
                    "tools_invoked": [],
                    "output_guard_passed": True,
                    "latency_ms": latency_ms,
                }
                rbac_store.log_audit(trace)
                return {
                    "product": "Thalven AI",
                    "blocked": True,
                    "reason": reason,
                    "reply": "[Request blocked by Thalven AI Layer 1 Guardrail]",
                    "spoken_summary": "Request blocked by security policy.",
                    "security_trace": trace,
                }

            tools_invoked: list[str] = ["hybrid_search_rbac"]
            retrieved = rbac_store.hybrid_search(req.message, role=req.role, match_limit=5)
            fenced = build_fenced_context(retrieved)
            authorized_ids = {str(c["chunk_id"]) for c in retrieved}

            combined_text = "\n".join(str(c["content"]) for c in retrieved)
            extracted = extract_structured_entities(combined_text, custom_pattern=req.regex_pattern)
            if any(extracted.values()):
                tools_invoked.append("regex_extractor")

            regex_result = None
            if req.regex_pattern:
                regex_result = validate_regex(req.regex_pattern, req.regex_samples)
                tools_invoked.append("validate_regex")

            if not retrieved:
                raw_reply = (
                    f"Insufficient authorized information for role '{req.role}' on query: {req.message}"
                )
            else:
                snippets = []
                for c in retrieved[:2]:
                    cite = f"[{c['title']} | p.{c['page']} | {c['chunk_id']}]"
                    snippets.append(f"{c['content']} {cite}")
                raw_reply = f"Thalven AI ({cfg.orchestrator_model}) grounded synthesis:\n" + "\n".join(snippets)

            verified_reply, rejected_cites = verify_citations(raw_reply, authorized_ids)
            out_blocked, out_reason, safe_reply = armor.screen_model_output(verified_reply)
            spoken = format_spoken_summary(safe_reply)

            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            trace = {
                "request_id": request_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "role": req.role,
                "input_guard_passed": True,
                "retrieved_chunk_ids": sorted(authorized_ids),
                "blocked_injection_chunks": fenced.quarantined_chunk_ids,
                "tools_invoked": tools_invoked,
                "output_guard_passed": (not out_blocked) and (len(rejected_cites) == 0),
                "latency_ms": latency_ms,
            }
            rbac_store.log_audit(trace)
            return {
                "product": "Thalven AI",
                "blocked": out_blocked,
                "reason": out_reason,
                "reply": safe_reply,
                "spoken_summary": spoken,
                "extracted_entities": extracted,
                "regex_validation": regex_result,
                "security_trace": trace,
            }

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {
            "status": "ok",
            "product": "Thalven AI",
            "live_model": cfg.live_voice_model,
            "cascaded_stt": cfg.stt_model,
            "cascaded_tts": cfg.tts_model,
        }

    @app.websocket("/ws/voice")
    async def voice_websocket(websocket: WebSocket) -> None:
        await websocket.accept()
        mode = websocket.query_params.get("mode", "live")
        await websocket.send_json({
            "type": "session_ready",
            "product": "Thalven AI",
            "mode": mode,
            "input_mime": LIVE_INPUT_MIME,
            "output_sample_rate": LIVE_OUTPUT_SAMPLE_RATE,
        })
        try:
            while True:
                message = await websocket.receive()
                if message.get("type") == "websocket.disconnect":
                    break
                if "bytes" in message and message["bytes"] is not None:
                    pcm = message["bytes"]
                    if not validate_pcm_frame(pcm):
                        await websocket.send_json({"type": "error", "detail": "Invalid 16-bit PCM frame"})
                        continue
                    await websocket.send_json({"type": "pcm_ack", "bytes_received": len(pcm)})
                elif "text" in message and message["text"] is not None:
                    result = run_cascaded_turn_guardrail(message["text"], armor)
                    await websocket.send_json({"type": "text_screened", **result})
        except WebSocketDisconnect:
            return

    return app
