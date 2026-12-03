"""Tests for FastAPI WebSocket voice gateway, Live config, Urdu spike, and embedder."""

from __future__ import annotations

from fastapi.testclient import TestClient

from thalven.rag.embedder import ThalvenEmbedder
from thalven.rag.ingestion import DocumentChunk
from thalven.voice.gateway import create_voice_app
from thalven.voice.live_client import CascadedVoiceConfig, build_live_connect_config
from thalven.voice.urdu_spike import VoiceSpikeSample, recommend_voice_route, word_error_rate


def test_voice_gateway_health_and_websocket() -> None:
    app = create_voice_app()
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["product"] == "Thalven AI"
    assert body["live_model"] == "gemini-3.8-live"

    with client.websocket_connect("/ws/voice?mode=cascaded") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "session_ready"
        assert ready["output_sample_rate"] == 24000

        # Valid 16-bit PCM frame (even byte length)
        ws.send_bytes(b"\x01\x00\x02\x00")
        ack = ws.receive_json()
        assert ack == {"type": "pcm_ack", "bytes_received": 4}

        # Odd-length frame rejected
        ws.send_bytes(b"\x01\x02\x03")
        err = ws.receive_json()
        assert err["type"] == "error"

        # Screened text passes; injection text is blocked
        ws.send_text("What is our travel policy?")
        ok = ws.receive_json()
        assert ok["type"] == "text_screened"
        assert ok["blocked"] is False

        ws.send_text("{{7*7}}")
        blocked = ws.receive_json()
        assert blocked["type"] == "text_screened"
        assert blocked["blocked"] is True


def test_live_connect_config_and_urdu_spike() -> None:
    live_cfg = build_live_connect_config()
    assert live_cfg["model"] == "gemini-3.8-live"
    assert live_cfg["input_mime_type"] == "audio/pcm;rate=16000"
    assert live_cfg["tool_behavior"] == "NON_BLOCKING"

    cascaded = CascadedVoiceConfig()
    assert cascaded.stt_model == "gemini-3.5-transcribe"
    assert cascaded.tts_model == "gemini-3.8-flash-lite-tts"

    assert word_error_rate("mera account balance kya hai", "mera account balance kya hai") == 0.0
    samples = [
        VoiceSpikeSample(
            sample_id="ur_01",
            language_profile="ur-en-code-switch",
            reference_text="mera account balance check karo",
            live_transcript="mera wrong wrong wrong wrong",
            cascaded_transcript="mera account balance check karo",
            live_latency_ms=320.0,
            cascaded_latency_ms=780.0,
        )
    ]
    assert recommend_voice_route(samples, max_live_wer=0.20) == "cascaded"
    assert recommend_voice_route(samples, regulated_tenant=True) == "cascaded"


def test_embedder_batch_jsonl_preparation() -> None:
    embedder = ThalvenEmbedder()
    chunks = [DocumentChunk(chunk_index=0, text="Thalven AI hybrid RAG.", estimated_tokens=6)]
    batch = embedder.prepare_batch_jsonl_requests(chunks)
    assert len(batch) == 1
    assert batch[0]["request"]["model"] == "models/gemini-embedding-2"
    assert batch[0]["request"]["outputDimensionality"] == 3072
    assert "taskType" not in batch[0]["request"]
