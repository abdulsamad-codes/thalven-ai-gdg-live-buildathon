"""Gemini 3.8 Live bidirectional WebSocket session builder and cascaded STT/TTS helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from thalven.config import validate_model_id
from thalven.voice.gateway import LIVE_INPUT_MIME, LiveVoiceSessionConfig


@dataclass(frozen=True)
class CascadedVoiceConfig:
    """Regulated cascaded voice pipeline (STT -> Model Armor -> ADK -> TTS)."""

    stt_model: str = "gemini-3.5-transcribe"
    tts_model: str = "gemini-3.8-flash-lite-tts"
    tts_language_code: str = "ur-PK"

    def __post_init__(self) -> None:
        validate_model_id(self.stt_model)
        validate_model_id(self.tts_model)


def build_live_connect_config(session_cfg: LiveVoiceSessionConfig | None = None) -> dict[str, Any]:
    """Build Gemini 3.8 Live API WebSocket config (16 kHz PCM in / 24 kHz PCM out, VAD, NON_BLOCKING)."""
    cfg = session_cfg or LiveVoiceSessionConfig()
    validate_model_id(cfg.model)
    return {
        "model": cfg.model,
        "config": {
            "response_modalities": ["AUDIO"],
            "realtime_input_config": {
                "automatic_activity_detection": {
                    "disabled": False,
                    "prefix_padding_ms": cfg.prefix_padding_ms,
                    "silence_duration_ms": cfg.silence_duration_ms,
                }
            },
            "input_audio_transcription": {},
            "output_audio_transcription": {},
        },
        "input_mime_type": LIVE_INPUT_MIME,
        "tool_behavior": cfg.tool_behavior,
    }


async def stream_pcm_to_live_session(
    genai_client: Any,
    pcm_chunks: list[bytes],
    session_cfg: LiveVoiceSessionConfig | None = None,
) -> list[bytes]:
    """Stream 16 kHz PCM chunks to client.aio.live.connect and collect 24 kHz audio responses."""
    live_cfg = build_live_connect_config(session_cfg)
    output_audio: list[bytes] = []

    async with genai_client.aio.live.connect(
        model=live_cfg["model"],
        config=live_cfg["config"],
    ) as session:
        for chunk in pcm_chunks:
            await session.send_realtime_input(
                audio={"data": chunk, "mime_type": live_cfg["input_mime_type"]}
            )
        async for response in session.receive():
            server_content = getattr(response, "server_content", None)
            if server_content and getattr(server_content, "model_turn", None):
                for part in server_content.model_turn.parts:
                    inline_data = getattr(part, "inline_data", None)
                    if inline_data and getattr(inline_data, "data", None):
                        output_audio.append(inline_data.data)
    return output_audio
