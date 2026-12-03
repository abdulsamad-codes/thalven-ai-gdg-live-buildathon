"""Dual-path voice gateway: Low-latency Live WebSocket (16/24 kHz PCM) & Guardrailed Cascaded STT/TTS."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from thalven.config import ThalvenConfig
from thalven.security.plugins import ModelArmorScreenPlugin
from thalven.telemetry import traced_span
from thalven.tools.regex_sandbox import validate_regex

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
    tenant_id: str = Field(default="default-tenant", min_length=1, max_length=64)
    user_id: str = Field(default="demo-user", min_length=1, max_length=64)
    regex_pattern: str | None = Field(default=None, max_length=512)
    regex_samples: list[str] = Field(default_factory=list)


_PLAYGROUND_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Thalven AI — Enterprise Assistant</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 780px; margin: 2rem auto; padding: 0 1rem; background: #0f172a; color: #e2e8f0; }
    h1 { color: #38bdf8; margin-bottom: 0.25rem; }
    .card { background: #1e293b; border-radius: 10px; padding: 1.25rem; margin-top: 1rem; }
    textarea, input { width: 100%; box-sizing: border-box; padding: 0.6rem; border-radius: 6px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; margin-top: 0.4rem; }
    button { margin-top: 0.8rem; padding: 0.6rem 1.2rem; border: none; border-radius: 6px; background: #38bdf8; color: #0f172a; font-weight: 600; cursor: pointer; }
    pre { background: #020617; padding: 0.8rem; border-radius: 6px; overflow-x: auto; }
  </style>
</head>
<body>
  <h1>Thalven AI</h1>
  <p>Enterprise Hybrid RAG, Sandboxed Regex Assistant &amp; Guardrailed Voice Gateway</p>
  <div class="card">
    <label>Prompt / Query</label>
    <textarea id="msg" rows="3" placeholder="Ask a question or test Base64 / PII redaction..."></textarea>
    <label>Optional Regex Pattern (validated in sandbox)</label>
    <input id="rx" placeholder="e.g. ^\\d{6}(\\d{4})$" />
    <label>Optional Regex Test Sample</label>
    <input id="sample" placeholder="e.g. 1234563082" />
    <button onclick="sendChat()">Send to Thalven AI</button>
    <pre id="out">Ready.</pre>
  </div>
  <script>
    async function sendChat() {
      const message = document.getElementById('msg').value || 'status';
      const rx = document.getElementById('rx').value.trim();
      const sample = document.getElementById('sample').value;
      const body = { message, regex_pattern: rx || null, regex_samples: sample ? [sample] : [] };
      const res = await fetch('/api/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) });
      document.getElementById('out').textContent = JSON.stringify(await res.json(), null, 2);
    }
  </script>
</body>
</html>
"""


def create_voice_app(
    config: ThalvenConfig | None = None,
    armor_plugin: ModelArmorScreenPlugin | None = None,
) -> FastAPI:
    """Create the FastAPI ingress & voice gateway for Thalven AI."""
    cfg = config or ThalvenConfig()
    armor = armor_plugin or ModelArmorScreenPlugin()
    app = FastAPI(title="Thalven AI Voice & Ingress Gateway")

    @app.get("/", response_class=HTMLResponse)
    async def playground() -> str:
        return _PLAYGROUND_HTML

    @app.post("/api/chat")
    async def chat(req: ChatRequest) -> dict[str, Any]:
        with traced_span("thalven.api.chat", tenant_id=req.tenant_id, user_id=req.user_id):
            blocked, reason = armor.screen_user_prompt(req.message)
            if blocked:
                return {
                    "product": "Thalven AI",
                    "blocked": True,
                    "reason": reason,
                    "reply": "[Request blocked by Thalven AI Model Armor policy]",
                }

            regex_result = None
            if req.regex_pattern:
                regex_result = validate_regex(req.regex_pattern, req.regex_samples)

            raw_reply = f"Thalven AI ({cfg.orchestrator_model}) processed query for tenant '{req.tenant_id}': {req.message}"
            out_blocked, out_reason, safe_reply = armor.screen_model_output(raw_reply)
            return {
                "product": "Thalven AI",
                "blocked": out_blocked,
                "reason": out_reason,
                "reply": safe_reply,
                "regex_validation": regex_result,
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
