"""Dual-path voice gateway: Low-latency Live WebSocket (16/24 kHz PCM) & Guardrailed Cascaded STT/TTS."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from thalven.config import ThalvenConfig
from thalven.security.plugins import ModelArmorScreenPlugin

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


def create_voice_app(
    config: ThalvenConfig | None = None,
    armor_plugin: ModelArmorScreenPlugin | None = None,
) -> FastAPI:
    """Create the FastAPI ingress & voice gateway for Thalven AI."""
    cfg = config or ThalvenConfig()
    armor = armor_plugin or ModelArmorScreenPlugin()
    app = FastAPI(title="Thalven AI Voice & Ingress Gateway")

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
