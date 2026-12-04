# Fix Log

## Stack detected

- Frontend: server-served static HTML, CSS, and vanilla JavaScript in `static/`; no React/Vite/Node build is configured.
- Backend: FastAPI with Pydantic v2, Google ADK, Google `google-genai`, and an identity-aware MCP broker.
- Retrieval: custom handbook parser/chunker; Gemini `gemini-embedding-2` or deterministic local fallback; PostgreSQL `pgvector` + `tsvector` with RRF; SQLite fallback for tests/offline development.
- Authentication: signed server token returned by the auth API and also stored in an HttpOnly session cookie; browser requests use credentials.
- Storage: PostgreSQL 17/pgvector for the live stack, SQLite for local tests; uploaded files are not part of the primary signed-department workspace flow.

## Commands

- Install: `pip install -e ".[dev]"`
- Start live stack: `python scripts/start_live.py`
- Test: `.venv\Scripts\python.exe -m pytest -v`
- Model gate: `.venv\Scripts\python.exe scripts/check_model_currency.py`
- Frontend build/lint: not configured; the app serves static files directly and the repository has no `package.json` or JS formatter/linter configuration.

## Routes and APIs inventoried

- Pages: `/` (signed-in overview), `/login`, `/signup`, `/workspace`, `/sources`, `/knowledge` (sources alias), `/analytics`, `/settings`, `/security`, `/architecture`.
- Auth/API: `GET /health`, `GET /api/session`, `POST /api/auth/signup`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.
- Workspace/API: `POST /api/chat`, `POST /api/voice/query`, `GET /api/sources`, `GET /api/quick-prompts`, `GET /api/security/events`, `GET /api/security/audit`, `POST /api/security/redteam`.
- Separate legacy voice/ingress app: `/`, `GET /api/documents`, `POST /api/ingest`, `POST /api/voice/transcribe`, `GET /api/audit`, `POST /api/chat`, `GET /health`, and `WS /ws/voice`. It uses campus roles and is not the signed-department workspace app.

## Fixes in this pass

### Text visibility and theme

- `static/styles.css`: made brand, headings, and labels solid high-contrast text; added matching light-theme surfaces and dark text so the existing appearance selector remains readable in both modes; adjusted disabled button opacity for legibility.
- `static/styles.css` and `static/surfaces.css`: corrected malformed empty `content` declarations that prevented decorative pseudo-elements from parsing.
- `static/tokens.css`: defined previously missing `--radius-pill` and `--shadow-3d` tokens.
- `static/app-chrome.js`: removed duplicate font stylesheet injection and made saved theme/font preferences safe when local storage is unavailable.
- HTML templates: added a local SVG favicon and basic page metadata; cache-busted the updated stylesheet.

### Click behavior and assets

- `static/workspace.js`: hide the source link when a citation has no URL instead of rendering a dead `href="#"` link.
- Added `static/favicon.svg` as a local mark so the app does not depend on a missing favicon request.

### Configuration and tests

- `.env.example`: documented runtime, Docker, MCP, telemetry, and Google configuration keys using placeholders only.
- `README.md`: added prerequisites, environment-variable reference, route/API overview, project map, and current limitations.
- `tests/test_spatial_ui.py`: added regressions for light/dark text contrast contracts, pseudo-element parsing, and missing CSS tokens.
- `tests/test_tdd_final_release.py`: added coverage for the previous brand and OR lexical retrieval changes.

## Folder inventory

- Root configs/docs: mapped `pyproject.toml`, `requirements.txt`, Docker files, `.env.example`, `AGENTS.md`, `GEMINI.md`, and `README.md`.
- `static/`: page templates, shared CSS, auth/workspace/chrome scripts, and spatial script inventoried; route and JS hook checks are in `tests/test_spatial_ui.py`.
- `src/thalven/`: FastAPI demo, voice gateway, auth, PostgreSQL/SQLite, ingestion, retrieval, MCP, security, and tool packages inventoried.
- `scripts/`, `migrations/`, `mcp/`, `db/`, `deploy/`, and `tests/`: inventoried via file list and existing verification suite.
- `sample_docs/handbook-source/`: nested upstream corpus intentionally excluded from source-code review and never modified.

## Verification and known limits

- Final verification: `pytest -v` reports **114 passed, 0 failed, 0 skipped**; live Gemini and PostgreSQL RLS tests ran and passed.
- `scripts/check_model_currency.py`, Python compilation, all four JavaScript syntax checks, and `git diff --check` passed.
- Route/auth/answer/RLS regression coverage is run through the pytest suite; the live API and PostgreSQL tests require external connectivity and credentials.
- This checkout has no JavaScript package manifest, Playwright installation, or browser automation runtime. Screenshot-based contrast, element hit-testing, and click-through audit could not be run here; see `audit/REPORT.md`.
- Current product pages do not include password-reset, organization admin, conversation-history management, or upload UI for the signed-department workspace. Those are recorded as scope gaps rather than silently simulated.
- A standalone, browser-driven visual audit and manual screen review remain outstanding; CSS/HTML static checks are not a substitute for screenshots.
