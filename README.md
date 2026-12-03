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
# GitLab Handbook Iteration 1

The local source checkout is `sample_docs/handbook-source`. Install the project with
`pip install -e ".[dev]"`, then run `python scripts/ingest_handbook.py` to index a deterministic
sample capped at 50 Markdown files per department (Engineering, Finance, Legal, People,
Security), plus a representative Legal PDF. `python scripts/ingest_handbook.py --full` opts into
the full supported handbook corpus. Local runs use deterministic offline embeddings and SQLite.

For PostgreSQL, apply `migrations/001_init.sql` as a database administrator, then run the same
CLI with `--database-url postgresql://...`. The connecting login must be a member of the
non-superuser `thalvin_app` role for ingestion and application retrieval; use the separate
`thalvin_readonly` principal for MCP Toolbox. Every application database operation must use
`tenant_transaction`, which sets the verified tenant, role, user, and department claims locally
for that transaction. `mcp/handbook-tools.yaml` exposes only the fixed, read-only
`search_handbook` query. The MCP connection must be established by a trusted identity-aware
broker that sets those same transaction-local claims; do not accept department as a tool input.

The Handbook answer helper returns extractive passages and source URL/path, department, heading,
page, and chunk ID citations, and abstains when lexical evidence is insufficient. Run the
verification suite with `pytest -v`.

## Phase 3 Iteration 2

The identity-aware MCP endpoint is started with `python -m thalven.mcp.identity_broker` after
setting `DATABASE_URL` to PostgreSQL and `JWT_SECRET_KEY` to the server-side signing secret.
It accepts only a signed bearer token on the MCP HTTP request and exposes only `query_text` to
the model. The broker verifies the claims, creates transaction-local tenant/role/user/department
settings, switches to the `thalvin_readonly` database role, then runs the fixed dense-plus-FTS
query. Caller identity is never accepted in MCP tool arguments. `build_handbook_runner` requires
the authenticated caller token and verification secret, and registers PolicyCheck, CallerScope,
Model Armor, and grounded output validation in order.

Set `THALVEN_TEST_POSTGRES_DSN` to a disposable PostgreSQL database reachable by an admin role
to run `tests/test_postgres_rls.py`. The test creates and drops an isolated schema, applies the
complete migration, makes the runtime role table owner, and verifies `FORCE ROW LEVEL SECURITY`
plus hybrid retrieval across Engineering, Finance, and Legal rows. It skips only when the server
cannot be reached; authentication, privilege, extension, or migration failures fail the test.
