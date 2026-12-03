# Thalven AI

**Thalven AI** is an enterprise assistant for **Hybrid RAG**, **Sandboxed Regex Authoring & Validation**, and **Dual-Path Bidirectional Voice**, built on Python 3.10+, Google ADK, MCP Toolbox, Google Cloud Model Armor, and PostgreSQL with `pgvector`.

## Architecture

1. **Ingress & Dual-Path Voice Gateway** ([gateway.py](src/thalven/voice/gateway.py), [live_client.py](src/thalven/voice/live_client.py))
   - **Low-Latency Live**: `gemini-3.8-live` over WebSockets (16 kHz PCM in / 24 kHz PCM out, VAD, `NON_BLOCKING` tools).
   - **Guardrailed Cascaded**: `gemini-3.5-transcribe` -> `ModelArmorScreenPlugin` -> ADK Runner -> `gemini-3.8-flash-lite-tts` (default for regulated or Urdu-heavy deployments via [urdu_spike.py](src/thalven/voice/urdu_spike.py)).
2. **Three-Layer Defense-in-Depth** ([plugins.py](src/thalven/security/plugins.py), [regex_guardrails.py](src/thalven/security/regex_guardrails.py))
   - **Layer 1 (Least-Privilege MCP)**: Fixed-statement, parameterized `SELECT` queries in [tools.yaml](mcp/tools.yaml) over `thalven_readonly` + `McpToolset` `tool_filter` allowlist.
   - **Layer 2 (Caller-Scoped RBAC & RLS)**: `PolicyCheckPlugin` (exfiltration gating), `CallerScopePlugin` (`user_id`, `tenant_id`, row caps, injection checks), and PostgreSQL `ENABLE/FORCE ROW LEVEL SECURITY` with transaction-scoped `SET LOCAL` ([schema.sql](db/schema.sql)).
   - **Layer 3 (Input/Output Screening)**: `ModelArmorScreenPlugin` with `with_decoded_base64`, Model Armor `HIGH` threshold screening, and deterministic 10-digit account redaction (`******3082`).
3. **Multimodal Ingestion, Two-Stage MRL Retrieval & Regex Sandbox** ([embedder.py](src/thalven/rag/embedder.py), [db_store.py](src/thalven/rag/db_store.py), [regex_sandbox.py](src/thalven/tools/regex_sandbox.py))
   - GPU-free PDF extraction with `PyMuPDF4LLM`, token-aware chunking (<8,192 tokens), `gemini-embedding-2` (Batch API JSONL), 768-d Stage 1 recall -> 3,072-d Stage 2 re-rank + `tsvector` RRF.
   - Subprocess-isolated `validate_regex` with input length caps and hard per-execution ReDoS timeouts.

## Active Model Catalog (December 2026)

| Workload | Model ID |
| --- | --- |
| Complex Regex & Security Orchestration | `gemini-4-hydrogen` / `gemini-4-carbon` |
| Balanced Coding & Agent Workflows | `gemini-3.8-flash` / `gemini-3.6-flash` |
| High-Volume Routing & Extraction | `gemini-3.5-flash-lite` |
| Bidirectional Voice | `gemini-3.8-live` / `gemini-3.8-live-extended-thinking` |
| Cascaded Voice (STT / TTS) | `gemini-3.5-transcribe` + `gemini-3.8-flash-lite-tts` |
| Multimodal Embeddings | `gemini-embedding-2` |

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]" httpx2 websockets
pytest -v
```

Run the NFR-01 model currency gate:

```bash
PYTHONPATH=src python scripts/check_model_currency.py
```

Run local PostgreSQL + `pgvector` + Thalven AI Gateway:

```bash
docker compose up --build
```
