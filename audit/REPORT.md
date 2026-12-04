# UI and route audit report

## Stack

The application uses static HTML/CSS/vanilla JavaScript served by FastAPI. The project has no JavaScript package manifest or configured browser test runner. Authentication and workspace pages are backed by signed server identity and PostgreSQL RLS; the separate voice/ingress gateway is a campus-role spike.

## Pages and routes

The route regression test requests the overview, login, signup, workspace, sources, knowledge alias, analytics, settings, security, and architecture pages. It checks expected HTML landmarks, every navigation target, static assets, JavaScript-referenced IDs/data hooks, and unauthenticated redirects for protected pages.

## Responsive and interaction checks

Static CSS checks cover the existing 1023px, 767px, and 420px navigation/layout breakpoints; drawers, wrapping, horizontal overflow clipping, and disabled button behavior. Existing JS handlers cover auth, sign-out, mobile navigation, command palette, quick asks, chat, stop, citation drawer, voice, answer actions, settings, security probes, and source filtering.

## Fixes recorded

- Added light-theme text and surface rules to match the existing theme control.
- Fixed malformed `content` declarations and missing CSS tokens.
- Removed duplicate font loading and guarded local preference storage.
- Removed the dead source-link fallback and added a local favicon.
- Added regression checks for these issues.

## Verification status

- Python test suite: **114 passed, 0 failed, 0 skipped**. Live Gemini and PostgreSQL RLS tests both ran and passed.
- Model currency check: **passed**; no deprecated models or banned sampling parameters in `src/`.
- Python compilation: passed for `src/`, `scripts/`, and `tests/`.
- JavaScript syntax: passed for `app-chrome.js`, `workspace.js`, `auth.js`, and `spatial-3d.js`.
- `git diff --check`: passed.
- Screenshot, browser console, real click interception, and contrast-ratio audit: **not run**. Playwright is not installed/configured, and the Windows visual automation runtime failed to initialize (`failed to write kernel assets: The system cannot find the path specified`).
- Frontend build/lint: **not applicable**; there is no frontend package/build configuration.

## Remaining product gaps

- No upload UI for the authenticated enterprise workspace; the separate ingress gateway is a distinct campus-role application and must not be treated as department-RLS upload.
- No password-reset, organization-admin, or conversation-history pages/API in the current workspace.
- External Google font delivery still depends on network access; system font fallbacks remain configured.
