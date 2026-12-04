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
pip install -e ".[dev]"
Copy-Item .env.example .env
pytest -v
```

Run the NFR-01 model currency gate:

```bash
PYTHONPATH=src python scripts/check_model_currency.py
```

### Run the secured local demo (PostgreSQL + MCP + ADK)

```bash
python scripts/start_live.py
```

The one-command launcher starts PostgreSQL and its signed MCP broker, reapplies both migrations safely,
seeds missing judge accounts, and indexes the 12-file-per-department sample when the index is
empty, switched to another embedding mode, or explicitly refreshed. Matching mode
metadata lets normal launches reuse an existing index without walking the Handbook checkout.
Gemini embedding requests are sent in batches of 25 with a 0.5-second
pause between batches and exponential retry for transient 429 responses. The launcher then
starts the local FastAPI server in the foreground and prints its URL after the health check.
Stop it with Ctrl+C. `docker compose up -d --build` remains available when you want the
containerized web app instead of the local launcher.

If Gemini reports that its daily embedding quota is exhausted, ingestion and retrieval switch
to matching deterministic 768-dimensional local vectors, and the selected sample is refreshed
to avoid mixing embedding spaces. Gemini 3.5 Flash Lite synthesis remains enabled.

The compose stack uses `pgvector/pgvector:pg17`, `migrations/001_init.sql`, and the account
schema in `migrations/002_auth_users.sql`. New accounts receive an employee role and one
validated department. Passwords are stored as salted PBKDF2 hashes. Login establishes a
signed, HttpOnly session cookie; the browser never chooses its own department or role.
Every text and voice request uses those signed claims, the fixed read-only MCP search,
transaction-local PostgreSQL RLS, and grounded citation/abstention checks.

Open <http://localhost:8080/login>. Use **Create an account** or sign in with one of the
five judge accounts listed on the page (`Password123!`). After sign-in, the workspace offers
the AI assistant, department-scoped sources, a guardrail lab, and an architecture view.
Browser voice input follows the same guarded `/api/voice/query` path as text. The UI shows
turn-local citation badges, source evidence, and stage-by-stage latency telemetry.

Judge accounts are seeded on startup when missing: `alex.eng@thalven.ai`,
`sara.fin@thalven.ai`, `omar.legal@thalven.ai`, `maya.people@thalven.ai`, and
`zane.sec@thalven.ai`. Each account is limited to its assigned department by PostgreSQL RLS.

### Ingest GitLab Handbook

The CLI defaults to 12 Markdown files per supported department plus representative PDFs.
Use `--limit 50` for the larger stratified sample; use `--full` to ingest the full corpus.
Use SQLite for an offline local run:

```bash
python scripts/ingest_handbook.py --database-url sqlite:///./thalven.db
```

To seed the compose database from the repository checkout after startup:

```bash
python scripts/ingest_handbook.py --database-url postgresql://postgres:localdevpassword@localhost:5432/thalven_db
```

Use `--full` only when intentionally indexing the entire local Handbook checkout:

```bash
python scripts/ingest_handbook.py --full --database-url postgresql://postgres:localdevpassword@localhost:5432/thalven_db
```

For a local non-container run, start the broker and demo in separate terminals after setting
`DATABASE_URL`, `JWT_SECRET_KEY`, and `MCP_TOOLBOX_URL` in `.env`:

```bash
python -m thalven.mcp.identity_broker
```

```bash
python -m uvicorn thalven.demo:app --host 127.0.0.1 --port 8080
```

### Verification

```bash
pytest -v
pytest -m live_api -v
```

The `live_api` gate skips when `GEMINI_API_KEY` is absent. With a key, it probes the requested
`gemini-embedding-001` endpoint separately, then tests grounded ADK retrieval through the
current `gemini-embedding-2` index and one out-of-scope abstention. These embedding spaces are
incompatible, so the legacy probe vector is never used for retrieval. Set
`THALVEN_TEST_POSTGRES_DSN` to a disposable admin Postgres DSN to run the live forced-RLS gate.

For production, replace all local passwords and signing keys with Secret Manager secrets,
provide a non-superuser `NOBYPASSRLS` login, use private service networking, and deploy the
MCP broker and API with narrow service identities.

### AWS EC2 deployment

The production Compose deployment is in `deploy/aws/docker-compose.prod.yml`; the idempotent
Ubuntu/EC2 setup script and operator guide are `deploy/aws/deploy.sh` and
`deploy/aws/AWS_DEPLOY.md`. It publishes only the web port; PostgreSQL and the identity-aware
MCP broker are reachable only on the private Compose bridge. The app uses `thalven_app`, and
the broker uses `thalven_readonly`; the migration administrator DSN is used only by the deploy
script. All three database principals must have independent credentials and the runtime roles
must remain `NOBYPASSRLS`.

On EC2, configure `.env` with `POSTGRES_DSN`, `MCP_POSTGRES_DSN`, `MIGRATOR_POSTGRES_DSN`,
`DB_APP_USER`, `DB_APP_PASSWORD`, `DB_MCP_USER`, `DB_MCP_PASSWORD`,
`POSTGRES_ADMIN_PASSWORD`, `SESSION_SIGNING_SECRET`, `MCP_BEARER_TOKEN`, and `GEMINI_API_KEY`.
The values must be unique production secrets; the sample values in `.env.example` are placeholders.
Set `ENVIRONMENT=production` and `OFFLINE_TEST_MODE=false`. Use `COOKIE_SECURE=true` when
HTTPS is provided by a load balancer or reverse proxy. Direct HTTP with `COOKIE_SECURE=false`
is only intended for a temporary EC2 smoke test.

```bash
cp .env.example .env
chmod 600 .env
# Edit .env with production values, then:
chmod +x deploy/aws/deploy.sh
./deploy/aws/deploy.sh
```

The deploy script validates settings without displaying secret values, starts PostgreSQL 17
with pgvector, applies the migrations, provisions/checks the restricted login roles and forced
RLS, then starts the MCP broker and web service. If the handbook index is empty and the local
`sample_docs/handbook-source` checkout exists on the EC2 host, it ingests the 12-file-per-
department sample. The local handbook checkout, docs, audits, tests, caches, `.env`, and local
database files are excluded from Docker build contexts.
```
# GitLab Handbook Iteration 1

The local source checkout is `sample_docs/handbook-source`. Install the project with
`pip install -e ".[dev]"`, then run `python scripts/ingest_handbook.py` to index a deterministic
sample capped at 12 Markdown files per department (Engineering, Finance, Legal, People,
Security), plus a representative Legal PDF. `python scripts/ingest_handbook.py --full` opts into
the full supported handbook corpus. Local runs use deterministic offline embeddings and SQLite.

For PostgreSQL, apply `migrations/001_init.sql` as a database administrator, then run the same
CLI with `--database-url postgresql://...`. The connecting login must be a member of the
non-superuser `thalven_app` role for ingestion and application retrieval; use the separate
`thalven_readonly` principal for MCP Toolbox. Every application database operation must use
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
settings, switches to the `thalven_readonly` database role, then runs the fixed dense-plus-FTS
query. Caller identity is never accepted in MCP tool arguments. `build_handbook_runner` requires
the authenticated caller token and verification secret, and registers PolicyCheck, CallerScope,
Model Armor, and grounded output validation in order.

Set `THALVEN_TEST_POSTGRES_DSN` to a disposable PostgreSQL database reachable by an admin role
to run `tests/test_postgres_rls.py`. The test creates and drops an isolated schema, applies the
complete migration, makes the runtime role table owner, and verifies `FORCE ROW LEVEL SECURITY`
plus hybrid retrieval across Engineering, Finance, and Legal rows. It skips only when the server
cannot be reached; authentication, privilege, extension, or migration failures fail the test.

## Prerequisites and configuration

- Python 3.10 or newer.
- Docker Desktop with Compose for the PostgreSQL/MCP live stack. SQLite-backed tests do not require Docker.
- `GEMINI_API_KEY` is optional for local startup. Without it, embeddings use the deterministic local fallback and answer synthesis is extractive.
- Copy `.env.example` to `.env` for local configuration. Never commit `.env`; replace the local signing/database passwords before exposing any service.

| Variable | Purpose | Local default |
| --- | --- | --- |
| `APP_ENV` | Runtime mode | `development` |
| `DATABASE_URL` | App database DSN | `sqlite:///./thalven.db` |
| `DATABASE_ADMIN_URL` | Optional migration/admin DSN | empty |
| `POSTGRES_DSN` | Production application DSN (`thalven_app`) | set in deployment `.env` |
| `MCP_POSTGRES_DSN` | Production broker DSN (`thalven_readonly`) | set in deployment `.env` |
| `MIGRATOR_POSTGRES_DSN` | Migration-only administrator DSN | set in deployment `.env` |
| `JWT_SECRET_KEY` | Signed session token secret | local placeholder; replace for deployment |
| `SESSION_SIGNING_SECRET` | Preferred shared browser/MCP caller-signing key | set in deployment `.env` |
| `GEMINI_API_KEY` | Optional Gemini embedding and synthesis access | empty |
| `GOOGLE_API_KEY` | Alternate Google SDK API key name | empty |
| `LLM_MODEL` | Synthesis model | `gemini-3.8-flash` |
| `FAST_MODEL` | Lightweight routing/synthesis model | `gemini-3.5-flash-lite` |
| `EMBEDDING_MODEL` / `EMBEDDING_DIM` | Embedding index model and dimensions | `gemini-embedding-2` / `768` |
| `MCP_TOOLBOX_URL` | Signed read-only broker endpoint | `http://127.0.0.1:5000/mcp` |
| `MCP_BROKER_URL` / `MCP_BEARER_TOKEN` | Production MCP endpoint and internal service secret | set in deployment `.env` |
| `ENVIRONMENT` / `APP_PORT` / `COOKIE_SECURE` | Deployment mode, published port, HTTPS cookie setting | `development` / `8080` / `false` |
| `DB_APP_USER` / `DB_APP_PASSWORD` | Restricted application DB principal | `thalven_app` / deployment secret |
| `DB_MCP_USER` / `DB_MCP_PASSWORD` | Restricted read-only broker DB principal | `thalven_readonly` / deployment secret |
| `GCP_PROJECT_ID` / `GCP_REGION` | Optional Google Cloud settings | empty / `us-central1` |
| `POSTGRES_ADMIN_PASSWORD` | Local Compose administrator password | configure locally |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | Local MCP database account | configure locally |

The remaining optional settings for voice, local demo identity, Model Armor, telemetry,
and local embedding-mode selection are listed in `.env.example`.

## Main routes and API

| Path | Purpose |
| --- | --- |
| `/login`, `/signup` | Signed-session authentication |
| `/`, `/workspace` | Overview and authenticated assistant |
| `/sources`, `/knowledge` | Department-scoped handbook sources |
| `/security`, `/architecture`, `/analytics`, `/settings` | Security, architecture, telemetry, and browser preferences |
| `GET /health` | Service health |
| `/api/auth/*` | Signup, login, logout, and current profile |
| `POST /api/chat`, `POST /api/voice/query` | Guarded text and browser-voice turns |
| `GET /api/sources`, `GET /api/quick-prompts` | Authenticated department-scoped corpus data |
| `/api/security/events`, `/api/security/audit`, `/api/security/redteam` | Security telemetry and guarded red-team probes |

FastAPI's OpenAPI page is available at `/docs` when the server is running.

## Project structure

```text
src/thalven/       FastAPI app, auth, RAG, storage, MCP, guardrails, and voice
static/            HTML templates, styles, and browser JavaScript
migrations/        PostgreSQL + pgvector and user-table migrations
mcp/               Read-only Toolbox query definitions
scripts/            Ingestion, launch, calibration, and verification commands
tests/              Offline, auth, RLS, retrieval, UI-route, and live integration tests
sample_docs/        Local fixtures and ignored Handbook checkout
docs/               Local blueprint documents (excluded from Git and Docker contexts)
audit/              Local project audit/prompt artifacts (excluded from Git and Docker contexts)
deploy/aws/         EC2 production Compose, deployment script, and operator guide
deploy/gcp/         Cloud Run service template
```

## Troubleshooting and current limits

- If Compose does not start, verify Docker Desktop is running and port `5432` is free. The SQLite test suite remains usable without it.
- If Gemini requests fail or quota is exhausted, confirm the index and query use the same recorded embedding mode; the launcher refreshes when the mode changes.
- If browser authentication loops, check that the server and MCP broker share the same `JWT_SECRET_KEY`, and that PostgreSQL is healthy.
- The enterprise workspace currently searches the GitLab Handbook corpus; it does not expose a user-upload page, conversation-history manager, password-reset flow, or organization-admin UI.
- Screenshot-based browser automation is not configured in this Python-only repository. The route and template-hook tests run under pytest; visual screenshots still need a browser runner.
