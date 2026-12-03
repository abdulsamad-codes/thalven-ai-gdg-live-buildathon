# Thalven AI — Global Architectural Invariants

Product Name: **Thalven AI** (Enterprise Assistant for Hybrid RAG, Regex Authoring/Validation, and Bidirectional Voice).

## Runtime & Environment
- Python **3.10+** is mandatory (`google-adk[mcp]` compatibility).
- `.gitignore` MUST block all `.env` and `.env.*` files, `__pycache__/`, and virtual environments. Never commit credentials or API keys to Git; use Google Cloud Secret Manager in production.

## Active Model Catalog (December 2026)
- Complex Regex, Security & Code Orchestration: `gemini-4-hydrogen` (default) or `gemini-4-carbon`. Configure `thinking_level`; reasoning cannot be turned off.
- High-Volume Routing, Subagents & Extraction: `gemini-3.5-flash-lite` (`minimal` thinking default for routing; `medium`/`high` for tool-calling subagents).
- Balanced Coding & Multi-Step Agent Workflows: `gemini-3.8-flash` or `gemini-3.6-flash`. Preserve Thought signatures on multi-turn tool calls; never prefill model turns.
- Native Bidirectional Voice Streaming: `gemini-3.8-live` or `gemini-3.8-live-extended-thinking` (16 kHz PCM in / 24 kHz PCM out).
- Cascaded Speech Pipeline: `gemini-3.5-transcribe` (or Cloud STT V2 Chirp 3) + `gemini-3.8-flash-lite-tts`.
- Multimodal RAG Embeddings: `gemini-embedding-2` (8,192 max input tokens, up to 3,072 dims via MRL; no `task_type` parameter).

## Banned Models & Parameters
- NEVER use deprecated models: `gemini-2.5-pro`, `gemini-2.5-flash`, `gemini-2.0-flash`, `gemini-3-pro-preview`, `gemini-3.5-flash`, `gemini-2.5-computer-use-preview-10-2025`, `gemini-3.1-flash-live-preview`, `gemini-2.5-flash-preview-tts`, `gemini-2.5-pro-preview-tts`, `gemini-3.1-flash-tts-preview`, `gemini-embedding-2-preview`, `text-embedding-004`.
- NEVER pass `temperature`, `top_p`, or `top_k` to Gemini 3.6+ / 3.5 Flash-Lite / 4.x models.

## Security & Defense-in-Depth
- System prompts are behavioral guidance only—never security boundaries.
- Enforce three-layer defense outside the LLM:
  1. Least-Privilege MCP Tool Boundary (`tools.yaml` fixed parameterized `SELECT` queries, read-only DB role, `tool_filter` allowlist). No `execute_sql` or open shell tools.
  2. Caller-Scoped RBAC (`PolicyCheck` + `CallerScopePlugin`) + PostgreSQL `ENABLE ROW LEVEL SECURITY` / `FORCE ROW LEVEL SECURITY` with transaction-scoped `SET LOCAL`.
  3. Input/Output Screening (`ModelArmorScreenPlugin` with `with_decoded_base64`, `sanitizeUserPrompt`, `sanitizeModelResponse`, and deterministic `redact_sensitive_patterns`).
- `before_tool_callback` MUST return `None` to allow execution; returning any `dict` (even `{}`) short-circuits and skips the tool call.
