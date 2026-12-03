# Thalven AI — Engineering and Security Invariants

## Project and runtime
- Thalven AI is a multi-tenant enterprise and campus/civic Agentic RAG assistant built with Python 3.10+, FastAPI, Pydantic v2, and the official `google-genai` SDK (`from google import genai`).
- Use strict typing and Pydantic validation at every untrusted input boundary.
- Keep `AGENTS.md` and `GEMINI.md` aligned. Existing project model rules in this file are authoritative: do not use deprecated Gemini model IDs or forbidden generation parameters.

## Identity, tenancy, and authorization
- Campus roles are `public`, `student`, `faculty`, and `admin`; enterprise roles are `admin`, `manager`, `employee`, and `auditor`. Do not conflate the two role domains.
- Trust tenant, user, role, and session identity only after signed-token or authenticated middleware verification. Never derive authorization from chat text or client-supplied role fields.
- Apply tenant, role, and classification filtering in the database query before ranking, retrieval context assembly, or model prompting.
- PostgreSQL tenant tables must use both `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY`. Every access sets tenant and role with transaction-local settings inside an explicit transaction. Runtime database roles must be non-superuser and `NOBYPASSRLS`.
- Agent tools are read-only, parameterized, allowlisted operations. Never expose arbitrary SQL, shell, filesystem, or unrestricted network tools.

## Defense in depth
- Layer 1 blocks malicious, oversized, encoded, or role-spoofing user input before retrieval and records safe audit decisions.
- Layer 2 enforces database authorization before reranking and quarantines retrieved instructions as untrusted data.
- Layer 3 grounds factual output in authorized citations and redacts secrets and sensitive personal data before delivery.
- System prompts are guidance, never a security boundary. Voice transcripts pass through the same input, retrieval, and output controls as text.

## Reliability and privacy
- SQLite/FTS5 and deterministic local embeddings provide offline development and tests. Missing API credentials must not prevent local operation.
- Emit structured JSON logs and traces without prompts, PII, credentials, tokens, or unredacted retrieved content.
- Bound uploads, model output, query results, regex execution, tool steps, and request rates.
- Add or update pytest coverage for each change. Run `pytest -v` after each implementation iteration and fix failures before continuing.

## Model catalog
- Current approved IDs are: `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.8-live`, `gemini-3.8-live-extended-thinking`, `gemini-3.5-transcribe`, `gemini-3.8-flash-lite-tts`, and `gemini-embedding-2`.
- Use only model IDs allowed by the active catalog in `src/thalven/config.py` and the catalog recorded in `GEMINI.md`.
- Never pass `temperature`, `top_p`, `top_k`, or `task_type` to the model families where the repository rules forbid them.
