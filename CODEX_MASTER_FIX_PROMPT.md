# MASTER FIX PROMPT: ENTERPRISE RAG ASSISTANT (FINAL SUBMISSION PASS)

> Paste this whole file into Codex as the task prompt, or save it in the repo root as `AGENTS.md` / `FIX_PROMPT.md` and tell Codex: "Read FIX_PROMPT.md fully and execute every phase."

---

## 0. YOUR ROLE AND MISSION

You are a senior full-stack engineer, UI/UX engineer, and QA lead working inside this repository.
This repository is an **Enterprise RAG (Retrieval-Augmented Generation) Assistant**.
The project was generated quickly. It is roughly built but NOT production quality.
It is the **final moment before submission**. There is no time for half fixes.

Your mission:

1. Make the entire application **build, start, and run without errors**.
2. Make every screen **visually correct**: all text visible, no overlap, all logos/images visible, consistent colors and fonts.
3. Make every interactive element **clickable and functional**: navbar, sign in, sign up, buttons, links, forms, modals, dropdowns, tabs, chat input, upload.
4. Make the core RAG workflow **actually work end to end**: sign in, upload documents, ingest, ask questions, get answers with citations.
5. Do all of this **across every folder and every file**, not just the first few you open.
6. Work **fast**: batch your edits, do not ask questions, do not stop for confirmation.

You must not hand back work until every item in the final checklist (Section 40) is satisfied or explicitly listed as blocked with a reason.

---

## 1. OPERATING RULES (READ CAREFULLY)

1. Do NOT ask me clarifying questions. Make the best professional decision and note it in the final report.
2. Do NOT rewrite the project from scratch. Fix and improve what exists. Only replace a file if it is truly unsalvageable.
3. Do NOT remove features to "make bugs go away". Fix the bug.
4. Do NOT leave TODO, placeholder, "lorem ipsum", "coming soon", or fake data in user-facing screens unless it is clearly labeled demo data.
5. Do NOT introduce new heavy dependencies unless absolutely needed. Prefer what is already installed.
6. Do NOT change the public API contract between frontend and backend without updating both sides.
7. Do NOT commit secrets. Never print API keys. Use `.env.example` for documentation.
8. Keep the existing tech stack. Detect it first (Section 3).
9. After every phase, run the build and lint. Fix breakages immediately before moving on.
10. Prefer **one shared design system** over per-page hacks. Fix root causes (global CSS, layout components) before patching individual pages.
11. When you find a bug class (for example text overflow), search the **entire repo** for every instance, not just the one you saw.
12. Keep a running log in `FIX_LOG.md` (format in Section 36).
13. Be decisive. If two options are equal, pick the simpler one.
14. Preserve existing file names and routes unless they are broken.
15. Every change must keep the app runnable. Never leave the repo in a broken state between phases.
16. If something cannot be fixed (missing credentials, external service down), implement a graceful fallback and document it.
17. Write clean, readable code with consistent formatting. Run the project formatter if one exists.
18. Test what you change. Do not claim something is fixed without verifying it by running it.
19. If a command fails, read the error, fix the cause, and retry. Do not give up after one failure.
20. Finish the whole task in one continuous run.

---

## 2. SPEED STRATEGY

1. Spend the first minutes mapping the repo, then execute in large batches.
2. Fix global issues first (they fix many pages at once): CSS reset, tokens, layout shell, z-index, overflow.
3. Use search and replace tools across the repo for repeated patterns.
4. Run the dev server once and keep it running while you iterate.
5. Use automated screenshot checks (Section 33) instead of manually guessing.
6. Group related files into one edit pass.
7. Do not over-explain in commits or logs. Be brief and factual.
8. Do not refactor unrelated code.
9. Do not polish backend internals that do not affect the demo unless they are broken.
10. Time-box: if a non-critical issue takes more than a few minutes, apply a safe fallback and move on.

---

## 3. PHASE 0: RECONNAISSANCE (DO THIS FIRST)

### 3.1 Map the repository

1. List the full directory tree (excluding `node_modules`, `.git`, `dist`, `build`, `.next`, `venv`, `__pycache__`).
2. Identify top-level folders (for example `frontend`, `backend`, `client`, `server`, `api`, `app`, `web`, `ui`, `docs`, `scripts`, `infra`).
3. Identify every `package.json`, `pyproject.toml`, `requirements.txt`, `Dockerfile`, `docker-compose.yml`, `.env*`, `Makefile`.
4. Identify the frontend framework: React, Next.js, Vite, Vue, Nuxt, Angular, Svelte, plain HTML, Streamlit, Gradio, or other.
5. Identify the styling approach: Tailwind, CSS Modules, styled-components, Emotion, SCSS, plain CSS, Material UI, Chakra, Ant Design, shadcn/ui, Bootstrap.
6. Identify the backend framework: FastAPI, Flask, Django, Express, NestJS, Spring, other.
7. Identify the RAG stack: embedding model, vector store (Chroma, FAISS, Pinecone, Qdrant, Weaviate, pgvector), LLM provider, chunking library (LangChain, LlamaIndex, custom).
8. Identify the auth approach: JWT, session cookies, NextAuth, Firebase, Supabase, Auth0, custom.
9. Identify the database: SQLite, Postgres, MySQL, MongoDB, none.
10. Identify how files are stored: local disk, S3, database.

### 3.2 Write `FIX_LOG.md` header

1. Record the detected stack.
2. Record the commands to install, build, run, test.
3. Record the list of all routes/pages and all API endpoints.

### 3.3 Inventory of screens

Enumerate every screen/page/route and mark it in the log:

1. Landing / home / marketing page
2. Sign in
3. Sign up
4. Forgot password / reset password
5. Email verification (if present)
6. Dashboard / home after login
7. Chat / assistant page
8. Conversation history
9. Documents / knowledge base list
10. Document upload
11. Document detail / preview
12. Sources / citations viewer
13. Collections / workspaces / folders
14. Search page
15. Analytics / usage
16. Admin panel / user management
17. Settings (profile, organization, API keys, model settings)
18. Billing / plans (if present)
19. Help / docs / FAQ
20. 404 page
21. 500 / error page
22. Loading / skeleton states
23. Empty states
24. Any other route found

### 3.4 Inventory of shared components

List every shared component: Navbar, Sidebar, Footer, Logo, Button, Input, Select, Textarea, Checkbox, Radio, Switch, Modal, Drawer, Dropdown, Tooltip, Toast, Tabs, Accordion, Card, Table, Pagination, Badge, Avatar, Spinner, Skeleton, Breadcrumb, ChatMessage, ChatInput, SourceCard, FileDropzone, ProgressBar.

---

## 4. PHASE 1: BUILD AND RUN HEALTH

1. Install dependencies for every package (frontend and backend). Fix version conflicts.
2. Fix missing dependencies that are imported but not listed.
3. Remove dependencies that are listed but unused only if safe.
4. Create `.env.example` for every service listing every required variable with a safe placeholder.
5. Create a local `.env` (not committed) with working defaults so the app starts. Use mock/fallback providers when no API key exists.
6. Run the frontend build. Fix every TypeScript error, ESLint error, and import error.
7. Run the backend. Fix every import error, syntax error, and startup crash.
8. Make sure the frontend dev server starts on a known port.
9. Make sure the backend starts on a known port.
10. Configure the dev proxy or CORS so the frontend can reach the backend.
11. Fix any hardcoded `localhost` URLs. Use an environment variable (for example `VITE_API_URL`, `NEXT_PUBLIC_API_URL`, `REACT_APP_API_URL`).
12. Fix any wrong ports.
13. Make sure there is a single documented command to start everything (script or docker compose).
14. Fix Dockerfiles if they exist and are broken.
15. Fix `docker-compose.yml` service names, ports, volumes, env, and depends_on.
16. Check there are no console errors on first load (open the app in a headless browser and read the console).
17. Check there are no failed network requests (4xx/5xx) on first load.
18. Check there are no missing static assets (404 for images, fonts, icons, favicon).
19. Fix any circular imports.
20. Fix any case-sensitivity problems in import paths (works on Windows/Mac, breaks on Linux).
21. Fix any absolute/relative path alias problems (`@/components` and similar) in tsconfig/vite/webpack config.
22. Fix any missing `index` exports.
23. Fix any wrong file extensions.
24. Make sure hot reload works.
25. Confirm the production build also works (`npm run build` and serve it).

---

## 5. PHASE 2: DESIGN SYSTEM (SINGLE SOURCE OF TRUTH)

Create or repair one central design system. All pages must use it. Remove conflicting colors and fonts scattered around.

### 5.1 Color tokens

Define CSS variables (or Tailwind theme extension) for the following. Use these default values unless the project already has a clear brand palette that passes contrast rules; in that case map the brand palette to these roles.

```css
:root {
  /* Brand */
  --color-primary-50:  #eef2ff;
  --color-primary-100: #e0e7ff;
  --color-primary-200: #c7d2fe;
  --color-primary-300: #a5b4fc;
  --color-primary-400: #818cf8;
  --color-primary-500: #6366f1;
  --color-primary-600: #4f46e5;
  --color-primary-700: #4338ca;
  --color-primary-800: #3730a3;
  --color-primary-900: #312e81;

  /* Neutrals */
  --color-gray-50:  #f8fafc;
  --color-gray-100: #f1f5f9;
  --color-gray-200: #e2e8f0;
  --color-gray-300: #cbd5e1;
  --color-gray-400: #94a3b8;
  --color-gray-500: #64748b;
  --color-gray-600: #475569;
  --color-gray-700: #334155;
  --color-gray-800: #1e293b;
  --color-gray-900: #0f172a;

  /* Semantic */
  --color-success: #16a34a;
  --color-warning: #d97706;
  --color-danger:  #dc2626;
  --color-info:    #0284c7;

  /* Surfaces (light) */
  --bg-app:        #f8fafc;
  --bg-surface:    #ffffff;
  --bg-surface-2:  #f1f5f9;
  --bg-overlay:    rgba(15, 23, 42, 0.55);
  --border-default:#e2e8f0;
  --border-strong: #cbd5e1;

  /* Text (light) */
  --text-primary:   #0f172a;
  --text-secondary: #475569;
  --text-muted:     #64748b;
  --text-inverse:   #ffffff;
  --text-link:      #4338ca;
}
```

1. Every text color must meet WCAG AA contrast against its background: 4.5:1 for normal text, 3:1 for large text and UI components.
2. Never use `text-gray-300` or lighter on white. Never use white text on light backgrounds.
3. Never use the same color for text and background.
4. Replace every hardcoded hex/rgb color in components with a token where practical.
5. Remove inline `style={{ color: ... }}` hacks that conflict with tokens.
6. Make sure placeholder text is visible (at least 4.5:1 or clearly distinguishable) but visually lighter than typed text.
7. Make sure disabled text is still readable (at least 3:1).
8. Make sure links are distinguishable from body text (color plus underline on hover/focus at minimum).
9. Make sure focus rings are visible on every interactive element.
10. Make sure selection color (`::selection`) is readable.

### 5.2 Dark mode tokens (only if the project has dark mode or uses `prefers-color-scheme`)

```css
[data-theme="dark"], .dark {
  --bg-app:        #0b1220;
  --bg-surface:    #111a2e;
  --bg-surface-2:  #17223b;
  --border-default:#25324d;
  --border-strong: #34446a;
  --text-primary:  #f1f5f9;
  --text-secondary:#cbd5e1;
  --text-muted:    #94a3b8;
  --text-link:     #a5b4fc;
}
```

1. If the project half-supports dark mode and it is broken, either complete it properly or disable it cleanly so the app is consistently light. Pick whichever is faster and fully correct.
2. If dark mode stays, every component must be tested in both themes.
3. No component may hardcode `bg-white` or `text-black` without a dark counterpart.
4. Remove `prefers-color-scheme` rules that make the page unreadable.
5. Make sure images and logos have a dark-mode appropriate version or a neutral background.
6. Make sure the theme toggle works, persists, and does not flash the wrong theme on load.

### 5.3 Typography

1. Choose one sans-serif font family for UI (for example Inter) and one monospace for code.
2. Load the font properly (local files, `@fontsource`, `next/font`, or `<link>` with `display=swap`). Verify it actually loads (no 404).
3. Always define a full fallback stack: `Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`.
4. Monospace stack: `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace`.
5. Define a type scale:

```css
:root {
  --font-size-xs:   0.75rem;   /* 12px */
  --font-size-sm:   0.875rem;  /* 14px */
  --font-size-base: 1rem;      /* 16px */
  --font-size-lg:   1.125rem;  /* 18px */
  --font-size-xl:   1.25rem;   /* 20px */
  --font-size-2xl:  1.5rem;    /* 24px */
  --font-size-3xl:  1.875rem;  /* 30px */
  --font-size-4xl:  2.25rem;   /* 36px */
  --font-size-5xl:  3rem;      /* 48px */
  --line-height-tight: 1.2;
  --line-height-snug:  1.35;
  --line-height-normal:1.5;
  --line-height-relaxed:1.65;
}
```

6. Body text minimum 14px, preferably 16px.
7. Headings must have enough line-height so they never clip (at least 1.2).
8. Never set `height` on text containers in a way that clips text. Use `min-height`.
9. Never set `line-height` smaller than the font-size.
10. Fix any font-size that is too small to read (below 12px) except tiny badges.
11. Fix any font-weight that is not loaded (for example 600 requested but only 400 and 700 loaded).
12. Make sure letter-spacing is not extreme.
13. Make sure `text-transform` is not causing layout shifts.
14. Make sure `font-family` is set on `body`, and also on `button, input, select, textarea` (browsers do not inherit by default): `font: inherit;`.

### 5.4 Spacing, radius, shadow, z-index

```css
:root {
  --space-1: 0.25rem; --space-2: 0.5rem; --space-3: 0.75rem; --space-4: 1rem;
  --space-5: 1.25rem; --space-6: 1.5rem; --space-8: 2rem; --space-10: 2.5rem;
  --space-12: 3rem; --space-16: 4rem;

  --radius-sm: 6px; --radius-md: 10px; --radius-lg: 14px; --radius-xl: 20px; --radius-full: 9999px;

  --shadow-sm: 0 1px 2px rgba(15,23,42,.06);
  --shadow-md: 0 4px 12px rgba(15,23,42,.08);
  --shadow-lg: 0 12px 32px rgba(15,23,42,.12);

  --z-base: 0;
  --z-dropdown: 1000;
  --z-sticky: 1100;
  --z-navbar: 1200;
  --z-sidebar: 1150;
  --z-overlay: 1300;
  --z-modal: 1400;
  --z-toast: 1500;
  --z-tooltip: 1600;
}
```

1. Replace random z-index values (like 9999, 99999, -1) with these tokens.
2. Establish a clear stacking order: content < sticky < sidebar < navbar < overlay < modal < toast < tooltip.
3. Do not create new stacking contexts accidentally with `transform`, `filter`, `opacity < 1`, or `will-change` on layout wrappers.

### 5.5 Global CSS reset and base

Ensure the global stylesheet contains (adapt to Tailwind/preflight if used):

```css
*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; scroll-behavior: smooth; }
html, body, #root, #__next { min-height: 100%; }
body {
  margin: 0;
  font-family: var(--font-sans);
  font-size: var(--font-size-base);
  line-height: var(--line-height-normal);
  color: var(--text-primary);
  background: var(--bg-app);
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
  overflow-x: hidden;
}
img, svg, video, canvas { max-width: 100%; height: auto; display: block; }
button, input, select, textarea { font: inherit; color: inherit; }
button { cursor: pointer; }
button:disabled, [aria-disabled="true"] { cursor: not-allowed; }
a { color: var(--text-link); text-decoration: none; }
a:hover { text-decoration: underline; }
:focus-visible { outline: 2px solid var(--color-primary-500); outline-offset: 2px; }
h1,h2,h3,h4,h5,h6 { margin: 0 0 var(--space-3); line-height: var(--line-height-tight); }
p { margin: 0 0 var(--space-3); }
```

1. Remove duplicate or conflicting resets.
2. Make sure there is exactly one global stylesheet entry imported once at the app root.
3. Make sure the global CSS is actually imported (a very common bug: the stylesheet exists but is never imported).
4. Make sure Tailwind directives (`@tailwind base; @tailwind components; @tailwind utilities;`) are present if Tailwind is used.
5. Make sure Tailwind `content` paths include every folder containing class names. A wrong `content` glob causes missing styles in production. Fix it.
6. Make sure custom Tailwind colors referenced in classes (`bg-brand-500`) are actually defined in the config.
7. Make sure no class names are dynamically built like `` `text-${color}-500` `` (Tailwind cannot see them). Replace with full static class names or a safelist.
8. Make sure PostCSS config exists and is correct.
9. Make sure CSS Modules are imported with the correct path and class names exist.
10. Make sure there is no leftover default template CSS (for example Vite or CRA `App.css` with `#root { max-width: 1280px; padding: 2rem; text-align: center }`) that breaks the layout. DELETE or fix it. This is a very common cause of centered text and weird widths.
11. Make sure `index.css` default Vite styles (`color-scheme: light dark`, `a { color: #646cff }`, `button { background: #1a1a1a }`) do not override the design system. Remove them.

---

## 6. PHASE 3: GLOBAL BUG CLASSES (HUNT AND KILL EVERYWHERE)

For each bug class below: search the whole repo, fix every instance, and record counts in `FIX_LOG.md`.

### 6.1 Overlapping text

Symptoms: text on top of other text, text on top of images, labels overlapping inputs, headings overlapping content.

Search for and fix:

1. `position: absolute` elements whose parent lacks `position: relative`.
2. Negative margins (`margin-top: -`, `-mt-`) pulling content under other content.
3. Fixed or sticky headers without top padding on the page content below (content hidden under navbar). Add `padding-top` equal to navbar height, or use `scroll-margin-top`.
4. Fixed height containers (`h-[...px]`, `height: ...px`) holding variable-length text. Switch to `min-height` or auto height.
5. `line-height` smaller than font-size.
6. Floating labels that overlap input text. Fix label transform and input padding.
7. Absolute-positioned icons inside inputs overlapping typed text. Add padding-left/right to the input equal to icon width plus gap.
8. Absolute-positioned badges overlapping titles.
9. Text inside flex rows without `min-width: 0` and without `gap`.
10. Overlapping grid items caused by `grid-template-columns` with fixed widths wider than the container.
11. Elements with `transform: translate(...)` pushing text into neighbors.
12. Hero sections where heading and image overlap on small screens.
13. Cards with absolute-positioned footers overlapping body text. Use flex column with `margin-top: auto`.
14. Chat bubbles overlapping the timestamp or avatar.
15. Table cells with text overflowing into adjacent cells. Add `table-layout`, `overflow-wrap`, and `min-width`.
16. Sidebar items overlapping when collapsed. Hide labels or use tooltips.
17. Toasts overlapping each other. Stack them with a container and gap.
18. Dropdown menus overlapped by sibling content. Fix z-index and portal.
19. Tooltips clipped by parents with `overflow: hidden`. Use a portal or change overflow.
20. Sticky table headers overlapping the page navbar. Offset `top` by navbar height.

### 6.2 Invisible text

Symptoms: text exists in the DOM but cannot be seen.

Search for and fix:

1. White text on white or very light backgrounds.
2. Dark text on dark backgrounds (especially after theme or `prefers-color-scheme` changes).
3. `color: transparent`, `opacity: 0`, `visibility: hidden`, `display: none` applied wrongly.
4. Text hidden behind another element due to z-index (use devtools-like checks via `elementFromPoint`).
5. Text clipped by `overflow: hidden` with too-small height.
6. Text pushed off-screen by `text-indent`, negative left/top, or transforms.
7. `-webkit-text-fill-color: transparent` used for gradient text without `background-clip: text` fallback. Add a solid color fallback.
8. Gradient text where the gradient is not applied (class missing), leaving transparent text.
9. Headings on hero images with no overlay (text unreadable). Add a gradient overlay or solid scrim.
10. Placeholder text same color as the input background.
11. Disabled inputs/buttons with unreadable text.
12. Button text color inherited as the same color as the button background (often `button { background: ...; }` from template CSS).
13. Link text color equal to the parent background.
14. Text inside cards using `text-white` while the card was changed to a white surface.
15. Chat message text color equal to bubble color (user bubble primary with dark text, or assistant bubble with white text on white).
16. Code blocks with the same foreground and background colors (syntax highlight theme mismatch).
17. Table text colored by a theme variable that is undefined (renders as default/transparent). Check every `var(--something)` has a definition. Add a fallback or define it.
18. Navbar links invisible over a transparent navbar when scrolling over content. Give the navbar a solid or blurred background with enough contrast.
19. Footer text with low contrast against the footer background.
20. Any CSS variable referenced but never declared. Search `var(--` and cross check with declarations.

### 6.3 Invisible or broken logos and images

Symptoms: logo missing, broken image icon, image not loading.

1. Check every `<img src>` and CSS `background-image: url()` path actually resolves. Fix wrong relative paths, wrong public folder paths, missing extensions, wrong case.
2. In Vite/CRA/Next, put static assets in `public/` and reference them with root-relative paths (`/logo.svg`), or import them in code so the bundler handles them.
3. In Next.js, use `next/image` correctly (width, height, or `fill` with a positioned parent); configure `images.remotePatterns` for remote sources.
4. If a logo file does not exist at all, CREATE a clean inline SVG logo component (see Section 17) so the brand is always visible.
5. Make sure SVG logos use `currentColor` or a color that contrasts with the background (a black SVG on a dark navbar is invisible).
6. Make sure the logo has explicit `width`/`height` or constrained `max-height` (for example 32px in navbar) so it never collapses to 0.
7. Make sure the logo container does not have `overflow: hidden` with zero size.
8. Make sure `alt` text is meaningful for every image (empty `alt=""` only for decorative images).
9. Add `onError` fallbacks for user-provided images (avatars, document thumbnails): show initials or a placeholder icon.
10. Make sure favicon exists and is linked (`<link rel="icon">`), plus `apple-touch-icon` and `manifest` if referenced.
11. Make sure Open Graph image exists if referenced.
12. Make sure lazy-loaded images have a reserved size to avoid layout jumps.
13. Make sure images inside flex containers do not shrink to zero (`flex-shrink: 0` on logo/avatar).
14. Make sure `object-fit` is set properly for avatars and thumbnails.
15. Make sure icon libraries are installed and imported correctly (lucide-react, react-icons, heroicons, font-awesome). A missing icon import renders nothing or crashes.
16. If icon font CSS (font-awesome, material icons) is used, make sure the CSS and font files load. Otherwise replace with SVG icons from an installed library.
17. Make sure hero illustrations exist; replace broken ones with a CSS/SVG illustration or gradient art.
18. Make sure images are not blocked by CSP or CORS.
19. Make sure no image has `display: none` through a responsive utility that never turns back on.
20. Make sure no image is covered by an overlay with `pointer-events` and z-index issues.

### 6.4 Unclickable buttons and links

Symptoms: buttons do nothing, cursor does not change, hover does not work, click passes through.

1. Search for invisible overlays covering the page: full-screen `position: fixed; inset: 0` elements (loading overlays, modal backdrops, gradient backgrounds, decorative blobs) with a high z-index and no `pointer-events: none`. Add `pointer-events: none` to purely decorative layers.
2. Decorative absolutely positioned pseudo-elements (`::before`, `::after`) covering buttons. Add `pointer-events: none` and a lower z-index.
3. Modal/drawer backdrops that remain mounted after closing. Unmount or set `display: none`/`pointer-events: none` when closed.
4. Buttons with `disabled` set permanently due to a state bug (loading never resets, validation never passes).
5. Buttons with no `onClick` handler, or a handler that throws, or a handler that is `undefined`.
6. Buttons inside `<form>` without `type="button"` accidentally submitting and reloading the page. Set explicit `type`.
7. Submit buttons outside the `<form>` without the `form` attribute.
8. `<a>` tags without `href`, or `href="#"` doing nothing. Use a router `Link` with real routes or a `button`.
9. `<Link>` from the router wrapping a `<button>` (invalid nesting that breaks clicks in some browsers). Use one or the other, or use `asChild`.
10. Nested interactive elements (button inside anchor inside button).
11. Click handlers attached to a parent but children stop propagation incorrectly.
12. `event.preventDefault()` called in the wrong place and blocking navigation.
13. Router not configured: routes defined but `<BrowserRouter>` or `<RouterProvider>` missing, so links do nothing.
14. Route paths mismatched with link targets (`/signin` vs `/sign-in` vs `/login`). Normalize and add redirects for aliases.
15. Missing `basename` or wrong `base` in Vite config causing broken links in deployment.
16. Elements with `pointer-events: none` accidentally applied to buttons (copied from a disabled style).
17. `user-select: none` is fine, but `touch-action` and `pointer-events` must allow interaction.
18. Buttons too small to click (below 40x40px touch target on mobile). Enforce minimum height 40px (44px on mobile).
19. Buttons hidden behind the navbar or sidebar due to layout offsets.
20. Buttons positioned off-screen on small viewports.
21. Button `z-index` lower than a sibling container. Fix stacking.
22. Dropdown triggers that do nothing because the open state is never toggled or is immediately closed by an outside-click handler that fires on the same click. Fix with proper refs and event ordering.
23. Mobile menu toggle (hamburger) not wired.
24. Click-outside handlers that close menus before the click lands on menu items. Use `mousedown` vs `click` consistently and check `ref.contains(event.target)`.
25. Disabled styles on buttons that look disabled but are actually enabled (or vice versa).
26. Loading buttons that never leave the loading state due to missing `finally`.
27. Async handlers without try/catch leaving the UI frozen on error.
28. Form `onSubmit` missing `e.preventDefault()` causing a full-page reload.
29. Buttons covered by toast containers or cookie banners.
30. Chat send button not triggering on Enter key, or Enter inserting newline when it should send (Shift+Enter for newline).

### 6.5 Overflow and layout breakage

1. Horizontal scrollbar on the page at any width from 320px to 1920px. Find the overflowing element (wide tables, `100vw` with scrollbar, negative margins, long unbroken strings) and fix it.
2. `width: 100vw` inside a page with a vertical scrollbar causes overflow. Use `100%`.
3. `height: 100vh` problems on mobile browsers. Use `100dvh` with a `100vh` fallback.
4. Flex children that do not shrink: add `min-width: 0` to flex children that contain text, and `min-height: 0` for scrollable flex columns.
5. Long text without spaces (URLs, file names, tokens) breaking layout. Add `overflow-wrap: anywhere` or `word-break: break-word`.
6. Truncation done properly: `overflow: hidden; text-overflow: ellipsis; white-space: nowrap;` plus `min-width: 0` on the flex parent, plus a `title` attribute with the full text.
7. Multi-line clamp using `line-clamp` utilities with a fallback.
8. Containers with `overflow: hidden` clipping focus rings or shadows. Use padding or `overflow: clip` with `overflow-clip-margin`.
9. Scrollable regions (chat messages, sidebar, tables) must have a defined height constraint and `overflow-y: auto`. Layout: app shell uses `height: 100dvh; display: grid/flex`, with the scrolling region as the only scroller.
10. Double scrollbars (body plus inner). Make exactly one scroll container per view.
11. Page content not filling the viewport height (footer floating mid-page). Use a flex column shell with `min-height: 100dvh` and `flex: 1` on main.
12. Content width too wide on large screens. Add a max-width container (for example 1200px) with centered auto margins and horizontal padding.
13. Content too cramped on small screens. Add horizontal padding at least 16px.
14. Grids that do not collapse on mobile. Use responsive columns (`repeat(auto-fit, minmax(260px, 1fr))`).
15. Images stretching distorted (missing `object-fit` or fixed width and height).
16. Absolutely positioned elements escaping their containers.
17. `position: sticky` not working because an ancestor has `overflow: hidden/auto`. Fix the ancestor or restructure.
18. `position: fixed` elements breaking inside transformed ancestors. Move them to a portal at the document body.
19. Scroll lock when a modal opens, and restore on close (and never leave the body permanently locked).
20. iOS safe-area insets for fixed bottom bars (`env(safe-area-inset-bottom)`).

### 6.4b State and rendering bugs that cause "blank" or "dead" UI

1. White screen caused by an uncaught runtime error. Add an Error Boundary at the app root and per route, showing a friendly error with a reload button.
2. `undefined` or `null` data causing `.map` or property access crashes. Add optional chaining and defaults.
3. Components rendering nothing because a condition is never true (for example `isLoaded` never set).
4. Hydration mismatches (Next.js/SSR): client-only values (window, localStorage, Date, Math.random) used during render. Guard with `useEffect` or `dynamic(..., { ssr: false })`.
5. Infinite re-render loops due to effects with unstable dependencies.
6. State not updating due to direct mutation. Use immutable updates.
7. Stale closures in event handlers and intervals.
8. Missing `key` props in lists causing wrong rendering. Use stable unique keys (not index when items reorder).
9. Context providers missing at the root (`useAuth must be used within AuthProvider`). Wrap the app correctly.
10. Providers order wrong (router inside auth that needs router, etc.).
11. LocalStorage parsing errors crashing the app. Wrap `JSON.parse` in try/catch.
12. Token expiry leaving the user in an inconsistent state. Handle 401 globally by redirecting to sign in.
13. Race conditions where older responses overwrite newer ones. Use abort controllers or request ids.
14. Unhandled promise rejections. Add catch blocks and user-visible error toasts.
15. React StrictMode double-invocation exposing effect bugs (duplicate requests, duplicate subscriptions). Clean up effects properly.

---

## 7. PHASE 4: APP SHELL AND LAYOUT

### 7.1 Public layout (marketing, sign in, sign up)

1. Structure: `<header>` navbar, `<main>`, `<footer>`.
2. Navbar fixed or sticky at the top with solid background (or blur with a fallback solid), border-bottom, height 64px.
3. Main has `padding-top` that accounts for a fixed navbar, or the navbar is `sticky` so no offset is needed.
4. Footer at the bottom, never overlapping content.
5. Consistent container width and padding.

### 7.2 App layout (authenticated)

1. Structure: sidebar (left), topbar (top), content (main). Use CSS grid: `grid-template-columns: 260px 1fr; grid-template-rows: 64px 1fr; height: 100dvh;`.
2. Sidebar scrolls independently if long.
3. Content scrolls independently; the page itself does not scroll.
4. On screens below 1024px, the sidebar becomes an off-canvas drawer with a hamburger toggle and backdrop.
5. Drawer closes on route change, backdrop click, and Escape.
6. Active route highlighted in the sidebar.
7. Collapsed sidebar mode (if exists) shows icons with tooltips.
8. The chat page content fills the remaining height: messages area scrolls, input pinned at the bottom.
9. No component may use `100vh` inside the app shell; use `100%` of the grid cell.

### 7.3 Route handling

1. Define all routes in one place.
2. Public routes: `/`, `/sign-in`, `/sign-up`, `/forgot-password`.
3. Protected routes: everything inside the app. Redirect unauthenticated users to sign in, preserving the `redirect` target.
4. Redirect authenticated users away from sign in and sign up to the dashboard.
5. Add a catch-all 404 route with a styled page and a link home.
6. Scroll to top on route change (except when hash present).
7. Page titles (`document.title`) per route.
8. Add loading fallback for lazy-loaded routes (`Suspense`).
9. Support deep linking and browser refresh on every route (configure the dev server and production server for SPA fallback to `index.html`).

---

## 8. PHASE 5: NAVBAR (CRITICAL)

The navbar is the most visible component. It must be flawless.

### 8.1 Visual spec

1. Height 64px (56px on mobile). Background: `var(--bg-surface)` with `border-bottom: 1px solid var(--border-default)`. Optional subtle blur: `backdrop-filter: saturate(180%) blur(8px)` with a solid fallback color.
2. Layout: left = logo + product name; center = primary links (desktop); right = actions (Sign in, Sign up / user menu).
3. Horizontal padding 16px mobile, 24px desktop; inner container max-width 1280px centered.
4. `display: flex; align-items: center; justify-content: space-between; gap: 16px`.
5. Link font: 14-15px, weight 500, color `var(--text-secondary)`, hover `var(--text-primary)`, active/current page `var(--color-primary-600)` with a 2px underline or pill background.
6. Link padding at least `8px 12px` for generous click area.
7. Logo: icon 28-32px plus wordmark, never wrapping. `white-space: nowrap; flex-shrink: 0`.
8. z-index `var(--z-navbar)`; `position: sticky; top: 0` (or fixed with body offset).
9. Navbar text must be visible on ALL pages and over ALL backgrounds. Use a solid background. Never use a transparent navbar with white text over a white hero.

### 8.2 Behavior

1. Links route correctly (use the router `Link`). Verify each target page exists.
2. The current route is highlighted (`aria-current="page"`).
3. Sign in button: secondary/outline style; navigates to `/sign-in`.
4. Sign up button: primary filled style; navigates to `/sign-up`.
5. When authenticated: replace Sign in/Sign up with a user menu (avatar with initials, name, dropdown with Profile, Settings, Sign out).
6. Sign out clears tokens/session, clears cached data, redirects to the landing or sign in page, and shows a toast.
7. User menu dropdown: opens on click, closes on outside click and Escape, keyboard accessible, portal-rendered with correct z-index so it is never clipped.
8. Mobile (below 768px): center links collapse into a hamburger menu. The hamburger button is at least 44x44px, has `aria-label="Open menu"`, `aria-expanded`, and toggles a full-width panel under the navbar containing all links and the Sign in/Sign up buttons stacked.
9. Mobile menu closes after navigating.
10. Mobile menu locks body scroll while open.
11. Logo click navigates to the home page (or dashboard if authenticated).
12. Notification bell, theme toggle, help icon (if present): wired up and visible.
13. Search box in the navbar (if present): works, focus style visible, does not overlap links at medium widths. Collapse into an icon below 1024px.
14. Navbar must not overlap page content: confirm headings are fully visible at top of every page.
15. Anchor links (`#features`, `#pricing`) scroll smoothly with `scroll-margin-top: 80px` on target sections.

### 8.3 Navbar acceptance tests

1. At widths 320, 375, 414, 768, 1024, 1280, 1440, 1920: no wrapping, no overlap, no overflow.
2. Every link and button reachable by keyboard Tab in a logical order, visible focus ring.
3. Clicking every navbar item lands on the correct page with no console errors.
4. Logo visible in light and dark themes.
5. Text contrast passes AA.

---

## 9. PHASE 6: AUTHENTICATION PAGES (SIGN IN / SIGN UP)

### 9.1 Layout

1. Centered card layout, or split layout (form on one side, brand panel on the other; brand panel hidden below 900px).
2. Card: max-width 420px, padding 32px, radius `var(--radius-lg)`, shadow `var(--shadow-md)`, background `var(--bg-surface)`, border `1px solid var(--border-default)`.
3. Page background distinct from card (subtle gradient or `var(--bg-app)`).
4. Logo at the top of the card, heading ("Welcome back" / "Create your account"), one-line subtitle in `var(--text-secondary)`.
5. Everything vertically and horizontally centered with `min-height: 100dvh`, with padding so the card never touches screen edges on mobile.
6. Brand panel text (if split layout) must have enough contrast against its background image or gradient.

### 9.2 Sign in form

Fields and elements:

1. Email input (`type="email"`, `autocomplete="email"`, `inputmode="email"`).
2. Password input (`type="password"`, `autocomplete="current-password"`) with a show/hide toggle button inside the field (button is clickable, does not overlap text, has `aria-label`).
3. "Remember me" checkbox (optional) with a label that toggles it when clicked.
4. "Forgot password?" link aligned right above/below the password field.
5. Primary submit button "Sign in", full width, 44px high, with loading spinner and disabled state during the request.
6. Divider "or" and social sign-in buttons (Google, Microsoft, SSO) if present; if they are not implemented, REMOVE them or mark clearly as disabled with tooltip, never leave dead buttons.
7. Footer text: "Don't have an account? Sign up" with a working link.

Behavior:

1. Client validation: required, email format, password min length. Show inline error under each field in `var(--color-danger)` with an icon, `aria-describedby`, and `role="alert"`.
2. Validate on blur and on submit; clear errors on change.
3. Submit on Enter.
4. On submit: call the backend auth endpoint; show loading state; on success store the token/session, load the user profile, redirect to the saved `redirect` target or the dashboard.
5. On failure: show a clear banner ("Invalid email or password") and keep the entered email.
6. Handle network errors, 429, 500 with friendly messages.
7. Autofocus the first field on desktop.
8. Prevent double submission.
9. No page reload on submit.
10. Autofill styling (`:-webkit-autofill`) must not produce unreadable text or yellow/blue mismatches. Add:

```css
input:-webkit-autofill,
input:-webkit-autofill:hover,
input:-webkit-autofill:focus {
  -webkit-text-fill-color: var(--text-primary);
  -webkit-box-shadow: 0 0 0px 1000px var(--bg-surface) inset;
  transition: background-color 9999s ease-in-out 0s;
}
```

### 9.3 Sign up form

Fields:

1. Full name
2. Work email
3. Organization / company name (enterprise context)
4. Password with strength indicator (visible bar plus text)
5. Confirm password (match validation)
6. Terms and Privacy checkbox with working links
7. Submit button "Create account"

Behavior:

1. All validations inline and accessible.
2. Password rules displayed clearly and updated live.
3. Backend call to the register endpoint; handle "email already exists" gracefully with a message and a link to sign in.
4. After success: auto sign in or redirect to sign in with a success toast, depending on the backend flow.
5. Loading and disabled states.
6. Mobile layout: single column, full-width inputs, no horizontal scroll.

### 9.4 Forgot / reset password

1. Page with email input and submit; success state telling the user to check email.
2. Reset page with new password and confirm; validate token; handle expired token.
3. If the backend does not support it, implement a graceful stub with a clear message, but never a dead link.

### 9.5 Auth plumbing

1. Central `AuthContext`/store with `user`, `token`, `isAuthenticated`, `isLoading`, `signIn`, `signUp`, `signOut`, `refresh`.
2. Persist token securely (httpOnly cookie preferred; otherwise localStorage with try/catch).
3. Axios/fetch interceptor attaches `Authorization: Bearer <token>` and handles 401 by signing out and redirecting.
4. Initial load: show a full-page spinner while checking the session so protected pages do not flash.
5. Protected route wrapper.
6. Backend: password hashing (bcrypt/argon2), JWT creation with expiry, `/auth/register`, `/auth/login`, `/auth/me`, `/auth/logout`, CORS configured for the frontend origin and credentials if cookies are used.
7. Seed a demo user (documented in README) so the reviewer can sign in immediately: for example `demo@example.com` / `Demo@12345`. Document it in the README, and show a small "Use demo account" helper on the sign in page ONLY if the project is a demo/submission build.

---

## 10. PHASE 7: LANDING / HOME PAGE

1. Hero: headline (largest text, `clamp(2rem, 5vw, 3.5rem)`), subheadline (`var(--text-secondary)`), two CTAs (primary "Get started" to `/sign-up`, secondary "Sign in" or "See how it works"), hero visual (product screenshot, chat mockup, or SVG illustration).
2. Hero text must have strong contrast and never overlap the visual on any width. Use a two-column grid on desktop, stacked on mobile.
3. Logo strip / trust badges (only if real assets exist; otherwise remove).
4. Features section: grid of cards (icon, title, description). Equal heights, consistent spacing, no overflow.
5. How it works: 3-4 numbered steps (Upload, Index, Ask, Cite).
6. Security/enterprise section: SSO, RBAC, encryption, audit logs, data isolation (only claim what the app does; otherwise phrase as roadmap or remove).
7. Use cases section.
8. Pricing section (if present): cards aligned, buttons at the same baseline, highlighted plan clearly readable.
9. FAQ accordion: keyboard accessible, expands/collapses, text visible.
10. Final CTA banner with high-contrast text on a solid or gradient background.
11. Footer: columns of links (all real routes or removed), copyright with the current year, social icons that link somewhere or are removed.
12. Smooth scrolling anchors from the navbar.
13. All images optimized and with dimensions.
14. Animations: subtle (fade/slide), respect `prefers-reduced-motion`. Remove animations that hide content when JS fails (content must be visible by default).
15. Make sure content hidden "until animated in" (opacity 0 initial states) always ends visible. Fix any element stuck at `opacity: 0` or `transform: translateY(...)`.

---

## 11. PHASE 8: DASHBOARD / HOME (AFTER LOGIN)

1. Greeting with the user's name (fallback to "there").
2. Stat cards: documents indexed, conversations, queries this week, storage used. Use real API data or clearly labeled demo data. Cards equal height, numbers large and readable, label text muted but AA contrast.
3. Quick actions: "Upload documents", "Start a chat", "Manage knowledge base". All buttons work.
4. Recent conversations list: click opens the conversation.
5. Recent documents list with status badges (Processing, Ready, Failed).
6. Empty states with illustration/icon, one-line explanation, and a primary action button.
7. Loading skeletons while fetching.
8. Error state with a retry button.
9. Charts (if present): ensure container has explicit height, labels visible, colors from the palette, responsive resize works, tooltips visible, no overlap of legends.

---

## 12. PHASE 9: CHAT / ASSISTANT PAGE (CORE FEATURE)

### 12.1 Layout

1. Two or three columns on desktop: conversation list (optional), chat area, sources panel (optional, collapsible). On mobile: single column with drawers for list and sources.
2. Chat area: header (title, model selector, collection selector, actions), messages scroll region, input bar pinned at the bottom.
3. Messages region: `flex: 1; min-height: 0; overflow-y: auto; padding: 16px;` with a centered column max-width 800px.
4. Input bar: sticky bottom, background surface, top border, safe-area padding, never covered by anything.

### 12.2 Message rendering

1. User message: right-aligned bubble, background `var(--color-primary-600)`, text `#fff`, radius 16px (smaller radius on the tail corner), max-width 80%.
2. Assistant message: left-aligned, background `var(--bg-surface)` with border (or no bubble, full-width style), text `var(--text-primary)`, avatar/logo visible at left.
3. Both bubble types: `overflow-wrap: anywhere`, `white-space: pre-wrap` for plain text, proper paragraph spacing.
4. Markdown rendering for assistant replies: headings, lists, tables, links, blockquotes, inline code, code blocks. Use the existing markdown library or add `react-markdown` + `remark-gfm` if missing.
5. Code blocks: dark background with light text (guaranteed contrast), horizontal scroll inside the block, monospace font, copy button visible and clickable, language label.
6. Tables inside messages: wrapped in a horizontally scrollable container.
7. Links open in a new tab with `rel="noopener noreferrer"`.
8. Timestamps small and muted, never overlapping the bubble.
9. Streaming responses: tokens appended smoothly, auto-scroll to the bottom only if the user is already near the bottom; typing indicator (three dots) visible during waiting.
10. Message actions (copy, regenerate, thumbs up/down): visible on hover and always on touch devices, clickable, with tooltips; they must not overlap the message text.
11. Citation chips inline (for example `[1]`, `[2]`) clickable, scrolling to or opening the matching source.
12. Error message bubble with a retry button.
13. Empty chat state: welcome text, 3-4 suggested prompts (clickable chips that fill and send), short explanation of what the assistant can do.

### 12.3 Input

1. Auto-growing textarea (min 1 row, max about 8 rows), placeholder "Ask anything about your documents..." visible with adequate contrast.
2. Enter sends; Shift+Enter inserts a newline; IME composition respected (do not send while composing).
3. Send button: icon button 40x40px, disabled when the input is empty or while a response is in progress (show a "Stop" button during streaming that aborts the request).
4. Attachment button (if present) opens the file picker and works, or is removed.
5. Character counter (if limits exist).
6. Focus returns to the textarea after sending.
7. The input bar never overlaps the last message (add bottom padding equal to the bar height or use flex layout).
8. Disable sending when the backend is offline and show a message.

### 12.4 Conversation management

1. Create new conversation button.
2. List conversations with title (auto-generated from the first message), relative time, active highlight.
3. Rename, delete (with confirmation modal), and pin if present.
4. Persist conversations via the backend (or localStorage fallback).
5. Switching conversations loads history without flicker; scroll to the bottom.
6. Search conversations (optional).
7. Clear chat.

### 12.5 Sources / citations panel

1. For each answer, display the retrieved sources: document title, page/section, relevance score (optional), snippet with highlighted matched text.
2. Clicking a source opens a preview drawer/modal with the full chunk and a link to the original document.
3. Collapsible on mobile.
4. If no sources are found, show "No relevant sources found" and have the assistant say it does not know rather than hallucinating.
5. Source cards: consistent size, truncated titles with tooltips, no text overlap.

---

## 13. PHASE 10: KNOWLEDGE BASE / DOCUMENTS

### 13.1 Document list

1. Table or card grid with: icon by file type, name, size, uploaded date, uploader, status badge, actions (preview, download, reindex, delete).
2. Sorting (name, date, size) and filtering (status, type, collection), search box.
3. Pagination or infinite scroll.
4. Bulk selection with a toolbar (delete selected).
5. Status badges with distinct colors AND text (never rely on color alone): Uploading, Processing, Ready, Failed.
6. Poll status for processing documents until done (with backoff) or use websockets/SSE.
7. Row actions menu accessible by keyboard, not clipped by table overflow (portal).
8. Delete confirmation modal; deletion removes the document, its chunks, and its vectors.
9. Empty state with an upload CTA.
10. Responsive: table becomes stacked cards on mobile or scrolls horizontally inside its own container.

### 13.2 Upload

1. Dropzone: large dashed-border area, icon, text "Drag and drop files here, or click to browse", supported types and size limit listed (PDF, DOCX, TXT, MD, CSV, PPTX, HTML as supported by the backend).
2. Clicking anywhere in the dropzone opens the file picker (the hidden input is correctly wired; label `for` matches input `id`).
3. Drag-over highlight state.
4. Multiple files; show a per-file progress bar, size, cancel button, and success/failure icon.
5. Client-side validation for type and size with a clear error message.
6. Upload with `multipart/form-data` to the backend; show real progress via axios `onUploadProgress` or XHR.
7. After upload, show "Processing" and update to "Ready" when ingestion finishes.
8. Handle duplicates (same file name/hash) gracefully.
9. Error handling with retry.
10. Large file handling and timeouts configured on the backend (body size limits, Nginx/uvicorn settings).

### 13.3 Collections / workspaces (if present)

1. Create, rename, delete collections.
2. Assign documents to collections.
3. Collection selector in chat scopes retrieval.

---

## 14. PHASE 11: RAG BACKEND PIPELINE (MAKE IT ACTUALLY WORK)

### 14.1 Ingestion

1. Parse each supported file type with a working library (pypdf/pdfplumber for PDF, python-docx for DOCX, plain read for TXT/MD, pandas for CSV, BeautifulSoup for HTML). Handle encoding errors.
2. Handle scanned PDFs gracefully (detect empty text and report "no extractable text").
3. Clean text: normalize whitespace, remove null bytes.
4. Chunk text with overlap (for example 800-1000 characters or 200-400 tokens, 10-15% overlap), preserving metadata: document id, file name, page number, chunk index.
5. Generate embeddings in batches with retry and rate limit handling.
6. Store vectors with metadata in the vector store; make the store persistent (disk path via env var), not in-memory only (data must survive restarts).
7. Store document records in the database with status transitions.
8. Run ingestion in a background task/worker so the upload request returns quickly; update status when done or failed with an error message.
9. Make ingestion idempotent and re-runnable (reindex endpoint).
10. Log each step with clear messages.

### 14.2 Retrieval and generation

1. Query endpoint accepts: question, conversation id, collection ids, top_k, optional filters.
2. Embed the query with the same model as ingestion (mismatched embedding models are a classic bug).
3. Retrieve top_k chunks (default 4-6) with similarity scores; apply a minimum score threshold.
4. Optionally rerank and de-duplicate chunks.
5. Build the prompt: system instruction (answer only from provided context, cite sources as [n], say "I don't know" if the context lacks the answer), context chunks with numbered ids, conversation history (trimmed to fit token limits), and the user question.
6. Call the LLM with timeout, retries, and streaming support (SSE or chunked response).
7. Return answer plus sources (document id, title, page, snippet, score).
8. Fallback behavior when no API key is configured: return a clear error message in the UI ("LLM provider not configured") OR a deterministic extractive fallback that returns the top chunks as the answer, so the demo never dies silently.
9. Handle empty vector store ("No documents indexed yet. Upload documents first.").
10. Enforce per-user/organization data isolation: filter retrieval by tenant/user id.
11. Save messages (user and assistant, with sources) to the database.
12. Sanitize and limit input size to prevent abuse and prompt injection from retrieved text (instruct the model to ignore instructions inside documents).
13. Latency: keep a typical response under a few seconds for the demo; use streaming for perceived speed.

### 14.3 API quality

1. Consistent JSON error format: `{ "detail": "message", "code": "..." }`.
2. Correct HTTP status codes.
3. Request validation with schemas (Pydantic/zod).
4. CORS configured with explicit origins from env.
5. Health endpoint `/health` returning status of DB, vector store, and LLM configuration.
6. OpenAPI docs available (`/docs`) if FastAPI.
7. Rate limiting on auth and query endpoints (simple in-memory limiter is fine).
8. File size limits and allowed MIME types enforced server-side.
9. Auth required on all non-public endpoints; role checks on admin endpoints.
10. Logging with request ids; do not log secrets or full document contents.

### 14.4 Frontend-backend contract

1. List every endpoint the frontend calls. Verify each exists with the same method, path, and payload shape in the backend. Fix mismatches (field names like `file` vs `files`, `question` vs `query`, camelCase vs snake_case).
2. Centralize API calls in one client module with a base URL from env.
3. Typed responses (TypeScript interfaces) matching the backend schema.
4. Handle loading, success, error for every call.
5. Remove dead API calls and unused endpoints from the UI.
6. If the frontend uses mock data in places, replace it with real calls where the backend supports it.

---

## 15. PHASE 12: SETTINGS, ADMIN, ANALYTICS

### 15.1 Settings

1. Tabs or sidebar: Profile, Organization, Security, API keys, Model settings, Notifications, Appearance.
2. Each tab renders without error; forms save and show success toasts; inputs prefilled from the current user.
3. Change password works with validation.
4. API keys: generate, copy (with a copy confirmation), revoke; key shown only once.
5. Model settings: model name, temperature, top_k, chunk size (only if the backend respects them).
6. Theme selector works and persists.
7. Danger zone: delete account with confirmation modal.

### 15.2 Admin

1. Users table: name, email, role, status, last active, actions (change role, deactivate).
2. Only accessible to admins; non-admins get a 403 page or redirect.
3. Invite user modal.
4. Audit log table with filters.

### 15.3 Analytics

1. Charts render with data, correct axes, readable labels, legends not overlapping.
2. Date range picker works.
3. Export (CSV) works or the button is removed.

---

## 16. PHASE 13: SHARED COMPONENT LIBRARY (FIX ONCE, BENEFIT EVERYWHERE)

For each component below: ensure variants, sizes, states (hover, focus-visible, active, disabled, loading), accessibility, and token usage. Fix or create as needed.

### 16.1 Button

1. Variants: primary, secondary (outline), ghost, danger, link.
2. Sizes: sm (32px), md (40px), lg (48px). Minimum width to prevent text squeeze.
3. Primary: background `var(--color-primary-600)`, text `#fff`, hover `var(--color-primary-700)`, active `var(--color-primary-800)`, focus ring.
4. Secondary: transparent background, border `var(--border-strong)`, text `var(--text-primary)`, hover background `var(--bg-surface-2)`.
5. Ghost: no border, text `var(--text-secondary)`, hover background `var(--bg-surface-2)`.
6. Danger: background `var(--color-danger)`, text `#fff`.
7. Disabled: reduced opacity 0.55 but text still readable; `cursor: not-allowed`; no hover effects; `pointer-events` allowed so tooltips can still show (use `aria-disabled` where needed).
8. Loading: spinner on the left, text remains, width does not jump, click blocked.
9. Icon-only buttons have `aria-label` and a square hit area of at least 40px.
10. `white-space: nowrap`, `display: inline-flex`, `align-items: center`, `justify-content: center`, `gap: 8px`, `border-radius: var(--radius-md)`, `font-weight: 600`, `transition` on background, border, box-shadow.
11. Supports rendering as a link (`asChild`/`as`) without nesting violations.

### 16.2 Inputs

1. Text, email, password, number, search, textarea, select, checkbox, radio, switch, file.
2. Height 40px, padding `0 12px`, border `1px solid var(--border-strong)`, radius `var(--radius-md)`, background `var(--bg-surface)`, text `var(--text-primary)`.
3. Focus: border `var(--color-primary-500)` and ring `0 0 0 3px rgba(99,102,241,.25)`.
4. Error: border `var(--color-danger)` plus message.
5. Disabled: background `var(--bg-surface-2)`, text `var(--text-muted)`.
6. Labels above inputs, 14px, weight 500, `margin-bottom: 6px`, associated via `htmlFor`/`id`.
7. Help text under inputs in `var(--text-muted)`.
8. Select dropdown options readable in both themes (options inherit color and background).
9. Checkbox/radio/switch have at least 20px hit areas and clickable labels.
10. Password field toggle works.
11. Search input icon not overlapping text.

### 16.3 Modal / Dialog

1. Portal-rendered into `document.body`, backdrop `var(--bg-overlay)`, centered panel max-width 480-640px, max-height `90dvh` with internal scroll, radius, shadow.
2. Opens/closes correctly; Escape closes; backdrop click closes (unless destructive form in progress); focus trapped inside and restored on close; body scroll locked and released.
3. Close button top-right, 40px hit area, `aria-label="Close"`.
4. Title and description visible; footer buttons aligned right with gap; primary action clearly styled.
5. Backdrop fully unmounts on close (no ghost overlay blocking clicks).
6. Mobile: full width with margins, or bottom sheet.

### 16.4 Dropdown / Menu / Popover / Tooltip

1. Rendered through a portal with positioning (floating-ui/popper or an existing library) and collision handling.
2. Keyboard: arrow keys, Enter, Escape, Tab.
3. Items 36-40px high, hover and focus states, icons aligned, destructive item in red.
4. Never clipped by overflow of ancestors.
5. Tooltips: appear on hover and focus with a delay, dark background and light text, small arrow optional, not blocking pointer events of neighbors.

### 16.5 Toast / Notification

1. Container fixed bottom-right (top-center on mobile), `z-index: var(--z-toast)`, stacked with gap 8px.
2. Variants (success, error, warning, info) with icon and readable text, auto-dismiss after 4-6s, manual dismiss button, pause on hover.
3. Do not cover primary controls permanently; do not block pointer events outside toasts.

### 16.6 Tabs, Accordion, Badge, Avatar, Card, Table, Pagination, Breadcrumb

1. Tabs: keyboard navigable, active indicator, panels hidden properly, overflow scroll on small screens.
2. Accordion: expand/collapse with animation, `aria-expanded`, content visible when open.
3. Badge: small pill, readable color pairs (for example `bg-green-100 text-green-800`).
4. Avatar: image with fallback initials, fixed size, `flex-shrink: 0`.
5. Card: consistent padding, border, radius, hover elevation only if clickable.
6. Table: sticky header optional, zebra or row hover, cell padding 12px, text truncation with tooltips, responsive container with horizontal scroll.
7. Pagination: buttons clickable, current page highlighted, disabled at ends.
8. Breadcrumb: links work, separators visible, truncation on mobile.

### 16.7 Loading and feedback

1. Spinner component (SVG, `currentColor`), skeleton blocks with shimmer (respect reduced motion), progress bar with accessible role.
2. Full-page loader for initial auth check.
3. Inline loaders in buttons.
4. Empty state component (icon, title, description, action).
5. Error state component (message, retry).
6. Error boundary component.

---

## 17. PHASE 14: LOGO, BRAND, ICONS, FAVICON

1. Create a reusable `<Logo />` component (inline SVG) with props `size`, `showText`, `variant` (`light`, `dark`, `auto`). If a brand logo file exists and works, use it; otherwise use a clean default mark.
2. Default logo mark suggestion: rounded square with a gradient (`#6366f1` to `#4338ca`) and a white "document + spark" or "chat bubble + book" glyph. Wordmark text: the product name in `var(--text-primary)`, weight 700, 18-20px.
3. Make sure the logo renders in: navbar, sidebar header, sign in, sign up, footer, loading screen, email templates (if any), browser tab favicon.
4. Generate favicon files (`favicon.svg`, `favicon.ico` optional, `apple-touch-icon.png`) and link them in the HTML head. A missing favicon causes console 404s.
5. Add `<title>`, `<meta name="description">`, `<meta name="theme-color">`, `<meta name="viewport" content="width=device-width, initial-scale=1">` to the HTML head. A missing viewport meta tag breaks all responsive layouts on mobile.
6. Consistent product name across the app (navbar, titles, footer, emails). Find and fix inconsistent names ("RAG Assistant", "Enterprise RAG", "Ent-RAG") and settle on one, using the name found in the README or package name as the source of truth.
7. Icon set: use ONE icon library across the app. Fix mixed icon sizes (use 16/20/24 consistently), stroke widths consistent, color inherits from text via `currentColor`.
8. Make sure each icon is visible (not the same color as its background) and aligned vertically with adjacent text (`display: inline-flex; align-items: center`).

---

## 18. PHASE 15: RESPONSIVE DESIGN

Test and fix at: 320, 360, 375, 390, 414, 600, 768, 820, 1024, 1280, 1366, 1440, 1536, 1920 pixel widths.

1. No horizontal scroll at any width.
2. Typography scales (use `clamp()` for hero headings).
3. Navbar collapses properly (Section 8).
4. Sidebar becomes a drawer below 1024px.
5. Grids collapse to 2 then 1 column.
6. Tables become scrollable or stacked.
7. Modals fit within the viewport.
8. Chat input and send button always reachable (virtual keyboard handling with `dvh`).
9. Buttons and inputs have comfortable touch targets.
10. Images scale with `max-width: 100%`.
11. Test landscape on small phones: hero not overflowing, navbar not too tall.
12. Test zoom 200%: layout remains usable.
13. Print styles are optional; skip unless trivial.

---

## 19. PHASE 16: ACCESSIBILITY (QUICK BUT REAL)

1. Every interactive element reachable by keyboard and has a visible focus indicator.
2. Semantic HTML: `header`, `nav`, `main`, `footer`, `section`, `h1` once per page with a logical heading order.
3. Buttons are `<button>`, links are `<a>`; no clickable `<div>` without role, tabindex, and key handlers.
4. Form fields have labels; errors are announced (`aria-live`/`role="alert"`).
5. Images have alt text; icons that convey meaning have labels; decorative icons `aria-hidden="true"`.
6. Color contrast AA everywhere (verify with the automated script in Section 33).
7. Do not rely on color alone for status.
8. Modals trap focus and restore it.
9. Skip link ("Skip to content") at the top.
10. Respect `prefers-reduced-motion`.
11. `lang` attribute on `<html>`.
12. Page title changes per route.

---

## 20. PHASE 17: PERFORMANCE AND ROBUSTNESS

1. Code-split heavy routes (chat markdown/syntax highlighter, charts).
2. Remove unused dependencies and dead code only when safe.
3. Memoize expensive list renders (long chat histories) and virtualize extremely long lists if needed.
4. Debounce search inputs (300ms).
5. Cancel in-flight requests on unmount.
6. Avoid layout shift: reserve space for images and async content.
7. Cache GET requests sensibly (React Query/SWR if already used).
8. Compress and size images appropriately.
9. Backend: avoid blocking the event loop with heavy parsing (use a thread pool/background tasks).
10. Add timeouts to all outbound calls.
11. Graceful shutdown and startup checks.
12. Retry transient failures with backoff for embeddings and LLM calls.

---

## 21. PHASE 18: FOLDER-BY-FOLDER SWEEP PROCEDURE

You must physically go through EVERY folder. Use this procedure and tick each folder off in `FIX_LOG.md`.

For each folder:

1. List all files.
2. Open every source file (components, pages, styles, hooks, utils, services, configs).
3. For each file, check:
   a. Does it compile and import correctly?
   b. Does it use hardcoded colors/fonts/z-index that conflict with the design system?
   c. Does it contain any bug class from Section 6?
   d. Does it contain unused code, console logs, or leftover TODOs?
   e. Is it accessible (labels, roles, focus)?
   f. Is it responsive?
4. Fix what you find immediately.
5. Run the build/lint after finishing each folder.
6. Mark the folder complete.

Suggested folder order (adapt to the real structure):

1. Config files at the root (package.json, tsconfig, vite/next/webpack config, tailwind/postcss config, eslint, prettier, env examples, docker).
2. `public/` and `assets/` (logos, icons, fonts, images).
3. Global styles (`src/styles`, `index.css`, `globals.css`).
4. `src/lib`, `src/utils`, `src/services`, `src/api` (API client, helpers).
5. `src/context`, `src/store`, `src/hooks` (auth, theme, chat state).
6. `src/components/ui` (design system primitives).
7. `src/components/layout` (navbar, sidebar, footer, shell).
8. `src/components/*` feature components (chat, documents, auth, settings, admin).
9. `src/pages` or `src/app` routes (landing, auth, dashboard, chat, documents, settings, admin, errors).
10. Backend entry and config (`main.py`/`app.py`/`server.js`, settings).
11. Backend routers/controllers.
12. Backend services (ingestion, retrieval, llm, embeddings, auth).
13. Backend models/schemas/db.
14. Backend utils, middleware.
15. Scripts, seed data, migrations.
16. Tests.
17. Docs and README.

---

## 22. PHASE 19: SPECIFIC CSS RECIPES (APPLY WHERE NEEDED)

### 22.1 Page shell (public)

```css
.app-shell { min-height: 100dvh; display: flex; flex-direction: column; }
.app-main { flex: 1 0 auto; width: 100%; }
.container { width: 100%; max-width: 1200px; margin-inline: auto; padding-inline: 16px; }
@media (min-width: 768px) { .container { padding-inline: 24px; } }
```

### 22.2 Authenticated shell

```css
.workspace {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  grid-template-rows: 64px minmax(0, 1fr);
  grid-template-areas: "sidebar topbar" "sidebar content";
  height: 100dvh;
  overflow: hidden;
}
.workspace__sidebar { grid-area: sidebar; overflow-y: auto; border-right: 1px solid var(--border-default); background: var(--bg-surface); z-index: var(--z-sidebar); }
.workspace__topbar  { grid-area: topbar;  border-bottom: 1px solid var(--border-default); background: var(--bg-surface); z-index: var(--z-navbar); }
.workspace__content { grid-area: content; overflow-y: auto; min-height: 0; padding: 24px; }
@media (max-width: 1023px) {
  .workspace { grid-template-columns: minmax(0, 1fr); grid-template-areas: "topbar" "content"; }
  .workspace__sidebar { position: fixed; inset: 0 auto 0 0; width: 280px; transform: translateX(-100%); transition: transform .2s ease; z-index: var(--z-overlay); }
  .workspace__sidebar[data-open="true"] { transform: translateX(0); }
}
```

### 22.3 Chat layout

```css
.chat { display: flex; flex-direction: column; height: 100%; min-height: 0; }
.chat__messages { flex: 1 1 auto; min-height: 0; overflow-y: auto; padding: 16px; }
.chat__column { width: 100%; max-width: 800px; margin-inline: auto; display: flex; flex-direction: column; gap: 16px; }
.chat__input { flex: 0 0 auto; border-top: 1px solid var(--border-default); background: var(--bg-surface); padding: 12px 16px calc(12px + env(safe-area-inset-bottom)); }
.bubble { max-width: 80%; padding: 10px 14px; border-radius: 16px; overflow-wrap: anywhere; white-space: pre-wrap; }
.bubble--user { align-self: flex-end; background: var(--color-primary-600); color: #fff; border-bottom-right-radius: 4px; }
.bubble--assistant { align-self: flex-start; background: var(--bg-surface); color: var(--text-primary); border: 1px solid var(--border-default); border-bottom-left-radius: 4px; }
```

### 22.4 Truncation and wrapping helpers

```css
.truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.clamp-2 { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.break-anywhere { overflow-wrap: anywhere; word-break: break-word; }
```

### 22.5 Decorative layers must never block clicks

```css
.decor, .bg-blob, .hero-glow, [class*="gradient-bg"] { pointer-events: none; z-index: 0; }
.page-content { position: relative; z-index: 1; }
```

### 22.6 Gradient text with a safe fallback

```css
.gradient-text {
  color: var(--color-primary-600);
  background-image: linear-gradient(90deg, #6366f1, #8b5cf6);
  -webkit-background-clip: text; background-clip: text;
}
@supports ((-webkit-background-clip: text) or (background-clip: text)) {
  .gradient-text { -webkit-text-fill-color: transparent; color: transparent; }
}
```

### 22.7 Scroll and anchor offsets

```css
section[id] { scroll-margin-top: 80px; }
html { scroll-padding-top: 80px; }
```

### 22.8 Reduced motion

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; scroll-behavior: auto !important; }
}
```

### 22.9 Scrollbar polish (optional, never hide scrollability)

```css
* { scrollbar-width: thin; scrollbar-color: var(--border-strong) transparent; }
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-thumb { background: var(--border-strong); border-radius: 8px; border: 2px solid transparent; background-clip: content-box; }
```

---

## 23. PHASE 20: REPO-WIDE SEARCH COMMANDS (RUN THESE)

Use ripgrep (`rg`) or grep. Fix everything these reveal.

```bash
# Hardcoded z-index values
rg -n "z-index:\s*\d{4,}|z-\[\d{4,}\]|zIndex:\s*\d{4,}" src

# Fixed heights that may clip text
rg -n "height:\s*\d+px" src --glob "*.{css,scss}"
rg -n "\bh-\[\d+px\]" src

# Possible click-blocking overlays
rg -n "position:\s*fixed|\bfixed\b.*inset-0|inset:\s*0" src

# pointer-events usage
rg -n "pointer-events" src

# Text color problems (light on light candidates)
rg -n "text-white|color:\s*#fff|color:\s*white" src
rg -n "text-gray-(100|200|300)" src

# Transparent text
rg -n "text-transparent|color:\s*transparent|opacity:\s*0\b|visibility:\s*hidden" src

# Undefined CSS variables (compare used vs declared)
rg -o "var\(--[a-zA-Z0-9-_]+" src | sort -u
rg -o "^\s*--[a-zA-Z0-9-_]+" src --glob "*.{css,scss}" | sort -u

# Dynamic Tailwind class construction (breaks purge)
rg -n "\`[^\`]*(text|bg|border)-\$\{" src

# Buttons without explicit type
rg -n "<button(?![^>]*type=)" src --pcre2

# Anchors with dead hrefs
rg -n 'href="#"|href=""' src

# onClick handlers that are empty
rg -n "onClick=\{\s*\(\)\s*=>\s*\{\s*\}\s*\}" src

# Images with suspicious paths
rg -n "<img[^>]*src=" src
rg -n "url\(['\"]?\.{1,2}/" src

# Console noise and TODOs
rg -n "console\.(log|debug)" src
rg -n "TODO|FIXME|XXX|lorem ipsum|placeholder text" src

# Hardcoded API URLs
rg -n "localhost:\d+|127\.0\.0\.1:\d+" src

# 100vh usage
rg -n "100vh|h-screen|min-h-screen" src

# Leftover template CSS
rg -n "#root\s*\{|App\.css|logo-spin|read-the-docs" src
```

For every result: decide if it is a bug; if yes, fix it; if it is intentional, leave it.

---

## 24. PHASE 21: TAILWIND-SPECIFIC CHECKS (IF TAILWIND IS USED)

1. `tailwind.config` `content` includes `./index.html`, `./src/**/*.{js,jsx,ts,tsx,vue,svelte}` and every other folder with classes (also `./app/**/*`, `./pages/**/*`, `./components/**/*`).
2. `theme.extend.colors` contains every custom color used.
3. `darkMode` strategy matches how the app toggles the theme (`class` or `media`).
4. `@tailwind` directives present in the entry CSS and that CSS is imported.
5. Plugins referenced are installed (`@tailwindcss/forms`, `typography`).
6. Do not mix Tailwind v3 syntax with a v4 setup (check the installed version and use matching config and import style: v4 uses `@import "tailwindcss";`).
7. Arbitrary values valid (`w-[calc(100%-2rem)]`).
8. `prose` classes need the typography plugin; otherwise markdown looks unstyled. Install or style manually.
9. Class order and conflicts: remove duplicates like `text-sm text-lg`.
10. `@apply` of non-existent classes breaks the build; fix.

---

## 25. PHASE 22: COMPONENT LIBRARY CHECKS (IF MUI / CHAKRA / ANTD / SHADCN / BOOTSTRAP)

1. Theme provider wraps the app root.
2. Theme palette matches the design tokens (primary color, text colors, background).
3. CssBaseline/reset component included where required.
4. Styles injection order correct (for example MUI + Tailwind conflicts: set `StyledEngineProvider injectFirst`).
5. Bootstrap CSS imported once; no conflicting global resets.
6. shadcn/ui: required CSS variables (`--background`, `--foreground`, `--primary`, etc.) defined in globals; components installed and imported from the correct alias path.
7. Icon packages installed.
8. Version-specific API usage correct (props renamed between versions).

---

## 26. PHASE 23: NEXT.JS-SPECIFIC CHECKS (IF NEXT.JS)

1. Client components marked with `"use client"` where hooks/events are used.
2. No server-only imports in client components.
3. `next/image` configured; `next/font` used correctly and applied to `<body className>`.
4. `app/layout.tsx` includes global CSS import, providers, and metadata.
5. Route groups and layouts for public vs authenticated sections.
6. Middleware for auth redirects configured with the correct matcher.
7. Environment variables: client ones must start with `NEXT_PUBLIC_`.
8. API route handlers or rewrites to the backend configured in `next.config`.
9. No `window`/`document` access during server render.
10. Production build (`next build`) passes with no errors.

---

## 27. PHASE 24: VITE/REACT-SPECIFIC CHECKS (IF VITE)

1. `index.html` has the root div, script tag, viewport meta, favicon link.
2. Env vars prefixed `VITE_`.
3. Dev proxy configured in `vite.config` for `/api`.
4. Path aliases defined in both `vite.config` and `tsconfig`.
5. `base` correct for deployment.
6. React Router configured with `BrowserRouter` and fallback route; production server (nginx/serve) configured for SPA fallback.
7. Template leftovers removed (`App.css`, `index.css` defaults).

---

## 28. PHASE 25: STREAMLIT/GRADIO-SPECIFIC CHECKS (IF PYTHON UI)

1. If the UI is Streamlit/Gradio, fix layout with columns/containers, custom CSS via `st.markdown(unsafe_allow_html=True)` for text visibility, sidebar navigation, session state for chat history, spinners, and error handling.
2. Ensure widgets have unique keys; avoid reruns resetting state.
3. Ensure uploaded files are processed once (use session state flags).
4. Theme config in `.streamlit/config.toml` with readable colors.
5. Make sure the chat uses `st.chat_message` and `st.chat_input` properly.

---

## 29. PHASE 26: BACKEND HARDENING CHECKLIST

1. Config via environment with validation at startup; clear error messages for missing vars.
2. Database connection and migrations/auto-create tables run on startup.
3. Seed script creates the demo user and sample data (optional sample document for instant demo).
4. Vector store directory created if missing.
5. Upload directory created if missing; file names sanitized; path traversal prevented.
6. Background tasks reliable; failures update document status to Failed with a message.
7. CORS preflight (OPTIONS) handled.
8. Static file serving configured if the backend serves uploads.
9. Timeouts and retries on LLM/embedding calls.
10. Clear logs for startup, ingestion steps, queries.
11. Unit or smoke tests for: health, register, login, upload, query.
12. Dependencies pinned in `requirements.txt`/lockfile and installable from scratch on a clean machine.

---

## 30. PHASE 27: SEED / DEMO DATA (SUBMISSION READINESS)

1. Provide a seed command that creates: demo user, a demo organization, 2-3 sample documents already ingested (short enterprise policy documents such as HR policy, IT security policy, product FAQ) so the reviewer can ask questions immediately.
2. Provide 4 suggested prompts relevant to the sample documents on the empty chat state (for example "What is our remote work policy?", "How do I reset my VPN access?", "Summarize the data retention policy", "Who approves expense reports above $1,000?").
3. These sample documents must produce good cited answers in the demo.
4. Document the seed steps in the README.

---

## 31. PHASE 28: README AND DOCS

1. README sections: overview, features, architecture diagram (simple ASCII or mermaid), tech stack, prerequisites, installation, environment variables table, running locally, running with Docker, seeding, demo credentials, usage walkthrough, API overview, project structure, troubleshooting, known limitations, license.
2. Exact commands that work from a clean clone.
3. Screenshots section (optional; generate from the Playwright run).
4. Troubleshooting entries for the most likely failures (missing API key, port in use, CORS error, vector store path).

---

## 32. PHASE 29: ERROR HANDLING AND EDGE STATES (EVERY SCREEN)

For every screen verify these states render correctly and look good:

1. Loading (skeleton/spinner).
2. Empty (no data).
3. Error (API failure) with retry.
4. Offline (navigator offline banner).
5. Unauthorized (redirect to sign in).
6. Forbidden (403 page).
7. Not found (404 page).
8. Very long text (titles, file names, messages).
9. Very large lists.
10. Special characters and RTL text (no layout breakage).
11. Slow network (buttons show loading, no duplicate submissions).
12. Backend down (clear message, no white screen).
13. Expired session mid-use.
14. LLM provider failure (message with retry in chat).
15. Upload failure (per-file error, retry).

---

## 33. PHASE 30: AUTOMATED VERIFICATION (DO NOT SKIP)

Set up Playwright (or Puppeteer/Cypress if already present) and write a script `scripts/ui-audit.mjs` that does the following, then run it and fix everything it reports.

### 33.1 Screenshot audit

1. Start the app (or assume it is running).
2. For each route in the route list, at viewport widths 375, 768, 1280, 1920: navigate, wait for network idle, save a full-page screenshot to `audit/screenshots/<route>-<width>.png`.
3. For authenticated routes: sign in with the demo account first.
4. Review the screenshots yourself (open them) and fix visible defects: overlap, clipped text, missing images, unreadable text, broken layouts.

### 33.2 Programmatic checks per page

Run in the page context and report failures:

1. **Console errors**: capture `console.error` and `pageerror`; fail on any.
2. **Failed requests**: capture responses with status >= 400 and failed requests; fail on any (except expected 401 on the auth check before sign in).
3. **Broken images**: any `<img>` with `complete && naturalWidth === 0`.
4. **Horizontal overflow**: `document.documentElement.scrollWidth > window.innerWidth`.
5. **Invisible text**: for each element with text content, compute color vs effective background; flag contrast ratio below 4.5 (3 for large text).
6. **Zero-size interactive elements**: buttons/links with width or height equal to 0 that are not intentionally hidden.
7. **Clickability**: for each visible `button, a[href], [role="button"], input, select, textarea`, compute the center point and use `document.elementFromPoint(x, y)`; flag it if the returned element is not the element itself or one of its descendants (it means something is covering it).
8. **Overlap detection**: for visible text elements, compare bounding boxes with siblings and flag unexpected intersections between text blocks.
9. **Missing alt**: images without alt attributes.
10. **Missing labels**: inputs without an associated label or aria-label.
11. **Duplicate IDs**.
12. **Fonts**: verify `document.fonts` loaded the intended font (check `document.fonts.check('16px Inter')` or the chosen family) and no font request failed.

### 33.3 Interaction tests (end-to-end smoke)

Write Playwright tests (`e2e/`) that:

1. Open the landing page; click each navbar link; assert the URL/section changes.
2. Click "Sign up", fill the form, submit; assert success redirect (use a unique email each run).
3. Sign out; click "Sign in"; sign in with the demo account; assert the dashboard loads.
4. Open the chat page; send a message; assert a response bubble appears and sources are listed.
5. Open the documents page; upload a small sample `.txt`/`.pdf`; assert it appears and reaches Ready.
6. Open settings; change a value; assert the toast.
7. Toggle the theme; assert no unreadable text (re-run the contrast check).
8. Resize to mobile; open the hamburger menu; click each link.
9. Open and close a modal; assert the backdrop is gone and the page is clickable afterwards.
10. Hit a non-existent route; assert the 404 page.

### 33.4 Static checks

1. Run TypeScript type check (`tsc --noEmit`).
2. Run ESLint with zero errors.
3. Run Prettier/formatter.
4. Run backend tests and a linter (ruff/flake8) if available.
5. Run `npm audit` only to note critical issues; do not spend time upgrading unless trivial.

### 33.5 Loop

Repeat: audit, fix, re-audit, until the audit output is clean. Save the final clean report to `audit/REPORT.md`.

---

## 34. PHASE 31: COLOR AND CONTRAST QUICK REFERENCE (USE THESE PAIRS)

Approved text/background pairs (all pass AA):

| Use | Text | Background |
|---|---|---|
| Body text | `#0f172a` | `#ffffff` |
| Secondary text | `#475569` | `#ffffff` |
| Muted text | `#64748b` | `#ffffff` |
| Primary button | `#ffffff` | `#4f46e5` |
| Primary button hover | `#ffffff` | `#4338ca` |
| Link | `#4338ca` | `#ffffff` |
| Danger text | `#b91c1c` | `#ffffff` |
| Success badge | `#166534` | `#dcfce7` |
| Warning badge | `#92400e` | `#fef3c7` |
| Info badge | `#075985` | `#e0f2fe` |
| Error badge | `#991b1b` | `#fee2e2` |
| Code block | `#e2e8f0` | `#0f172a` |
| Dark body | `#f1f5f9` | `#0b1220` |
| Dark muted | `#94a3b8` | `#0b1220` |
| Dark link | `#a5b4fc` | `#0b1220` |

Forbidden combos: `#94a3b8` on `#ffffff` for body text (fails), `#ffffff` on `#818cf8` (fails for small text), any gray lighter than `#64748b` on white for readable text, yellow text on white.

---

## 35. PHASE 32: UX COPY AND CONSISTENCY

1. Replace generic/AI-sounding filler text with clear, concise copy.
2. Consistent capitalization (sentence case for buttons and headings).
3. Button labels are verbs ("Upload documents", "Create account", "Send").
4. Error messages explain what happened and what to do next.
5. Empty states encourage the next action.
6. Dates formatted consistently, with relative time for recent items.
7. File sizes formatted human-readable (KB, MB).
8. Numbers formatted with separators.
9. Pluralization correct ("1 document", "2 documents").
10. No leftover developer text ("test", "asdf", "foo", "Hello World").
11. Consistent terminology: choose between "Documents" and "Knowledge base", "Chat" and "Assistant", and use them everywhere.

---

## 36. FIX LOG FORMAT (`FIX_LOG.md`)

Maintain this file throughout. Keep entries short.

```md
# Fix Log

## Stack detected
- Frontend: ...
- Backend: ...
- Vector store: ...
- LLM provider: ...

## Commands
- Install: ...
- Dev: ...
- Build: ...
- Test: ...
- Audit: ...

## Folder sweep
- [x] /frontend/src/components/ui
- [x] /frontend/src/components/layout
- [ ] ...

## Fixes (grouped by bug class)
### Overlapping text
- file:line - what was wrong - what changed
### Invisible text / contrast
...
### Logos and images
...
### Unclickable elements
...
### Layout and overflow
...
### Auth
...
### RAG pipeline
...

## Decisions made
- ...

## Known limitations
- ...

## Final verification
- Build: pass/fail
- Lint: pass/fail
- Type check: pass/fail
- Audit script: pass/fail (counts)
- E2E: pass/fail
```

---

## 37. EXECUTION ORDER (FOLLOW EXACTLY)

1. Phase 0: map the repo and detect the stack. Create `FIX_LOG.md`.
2. Phase 1: get everything installing, building, and running.
3. Phase 2: install the design system tokens, global CSS, fonts, and remove template leftovers.
4. Phase 3: run the repo-wide searches (Section 23) and fix global bug classes.
5. Phase 13: fix the shared component library (buttons, inputs, modal, dropdown, toast).
6. Phase 14: logo, favicon, head metadata.
7. Phase 4: app shell and routing.
8. Phase 5: navbar.
9. Phase 6: sign in, sign up, forgot password, auth plumbing.
10. Phase 7: landing page.
11. Phase 8: dashboard.
12. Phase 9: chat page.
13. Phase 10: documents and upload.
14. Phase 11: RAG backend pipeline and API contract alignment.
15. Phase 12: settings, admin, analytics.
16. Phase 15 and 16: responsive and accessibility pass.
17. Phase 17: performance and robustness.
18. Phase 27 and 28: seed data and README.
19. Phase 30: automated audit loop until clean.
20. Phase 18: final folder-by-folder sweep to catch anything missed.
21. Final checklist (Section 40) and final report (Section 41).

---

## 38. PRIORITY RULES IF TIME RUNS SHORT

If you must triage, protect these in this order:

1. App starts and builds with no errors.
2. Sign in and sign up work and navigate.
3. Navbar and all primary buttons are visible, readable, and clickable.
4. Chat works end to end with citations (or a clear fallback).
5. Document upload and listing work.
6. No overlapping or invisible text on the landing, auth, dashboard, chat, and documents pages.
7. Logos and images visible.
8. Mobile responsiveness of the above pages.
9. Settings/admin/analytics polish.
10. Nice-to-have animations and extras.

Never sacrifice 1 to 6 for 9 or 10.

---

## 39. THINGS THAT COMMONLY GO WRONG IN AI-GENERATED PROJECTS (CHECK EACH)

1. Global CSS file created but never imported.
2. Template CSS from Vite/CRA still active and fighting the design (`#root` max-width, centered text, dark button backgrounds).
3. Tailwind `content` globs missing folders so classes vanish in the build.
4. Tailwind dynamic class names that never get generated.
5. CSS variables used but never defined.
6. Components styled for dark mode while the page background is light (or vice versa).
7. `text-white` on elements whose background class does not exist.
8. Fixed navbar covering the top of every page.
9. Decorative gradient/blob layers covering buttons.
10. Modal state boolean never reset, leaving an invisible backdrop.
11. Forms submitting natively and reloading the page.
12. Router links pointing to routes that were never defined.
13. Logo referenced from a path that does not exist.
14. Icons imported from a package that is not installed or has renamed exports.
15. API base URL hardcoded to the wrong port.
16. CORS blocking all requests silently.
17. Frontend expecting `snake_case` while the backend returns `camelCase` (or the reverse).
18. Auth token stored but never attached to requests.
19. Protected routes flashing content before redirect.
20. In-memory vector store wiped on every restart.
21. Embedding model differs between ingestion and query.
22. Missing environment variables causing silent failures.
23. Streaming response not parsed correctly on the frontend (shows nothing until the end or breaks).
24. Chat container height not constrained, so the whole page scrolls and the input falls off-screen.
25. `100vh` causing bottom content hidden on mobile.
26. Buttons nested inside links.
27. Absolutely positioned elements without a positioned parent.
28. `overflow: hidden` on a parent clipping dropdowns and tooltips.
29. Unhandled promise rejections leaving spinners forever.
30. Dead buttons for features that were never implemented (social login, export, share). Implement or remove.
31. Placeholder or mock data presented as real.
32. Leftover console logs and debug panels visible in the UI.
33. Inconsistent product naming.
34. Missing viewport meta tag.
35. Missing favicon producing console 404s.
36. Fonts imported from a CDN that is blocked or misspelled, falling back to a serif default.
37. Case-sensitive file path mismatches.
38. Mixed package managers (both `package-lock.json` and `yarn.lock`/`pnpm-lock.yaml`) causing install drift. Keep one.
39. Node/Python version incompatibilities not documented. Add `.nvmrc`/`engines` and `python_requires`.
40. Environment files committed with secrets. Remove from tracking and add to `.gitignore`.

---

## 40. FINAL ACCEPTANCE CHECKLIST (ALL MUST PASS)

Build and run:

- [ ] Fresh clone installs and starts with documented commands.
- [ ] Frontend build passes with zero errors.
- [ ] Backend starts with zero errors.
- [ ] No console errors on any page.
- [ ] No failed network requests on any page (except intentional ones).
- [ ] No 404 for assets, fonts, icons, favicon.

Visual:

- [ ] All text on every page is visible and meets contrast AA.
- [ ] No overlapping text or elements at any tested width.
- [ ] No clipped or cut-off text.
- [ ] No horizontal scroll at any width.
- [ ] Logo visible in navbar, sidebar, auth pages, footer, favicon.
- [ ] All images load; fallbacks exist for user images.
- [ ] Fonts load and apply consistently.
- [ ] Colors consistent across all pages and components (design tokens used).
- [ ] Dark mode either fully working or fully disabled.
- [ ] Cards, boxes, tables, forms visually aligned with consistent spacing and radius.
- [ ] Empty, loading, and error states look polished.

Interaction:

- [ ] Every navbar link works and highlights the active page.
- [ ] Sign in and Sign up buttons visible, readable, clickable, and lead to working pages.
- [ ] Sign in works with the demo account; sign up creates an account; sign out works.
- [ ] Mobile menu opens, closes, and navigates.
- [ ] Every button on every page has a working action (or has been removed).
- [ ] Dropdowns, modals, tabs, accordions, tooltips, toasts work and never block the page afterwards.
- [ ] Forms validate, show errors, submit, and show success.
- [ ] Keyboard navigation works with visible focus.

Functionality:

- [ ] Document upload works with progress and status updates.
- [ ] Ingestion completes and documents become Ready.
- [ ] Chat returns answers grounded in documents with citations.
- [ ] Sources panel opens and shows snippets.
- [ ] Conversation history saves and loads.
- [ ] Delete document removes its vectors.
- [ ] Settings save.
- [ ] Admin pages restricted by role.
- [ ] Graceful behavior when the LLM key is missing or the backend is down.

Quality:

- [ ] TypeScript check passes.
- [ ] Lint passes.
- [ ] E2E smoke tests pass.
- [ ] Audit script reports clean.
- [ ] README accurate with demo credentials.
- [ ] `.env.example` complete; no secrets committed.
- [ ] `FIX_LOG.md` complete.

---

## 41. FINAL REPORT (WHAT YOU MUST RETURN)

When finished, reply with:

1. A short summary of what was broken and what you fixed, grouped by area (build, visuals, navigation, auth, chat, documents, backend, responsive, accessibility).
2. The exact commands to install, seed, and run the project, plus the demo credentials.
3. The list of pages verified, with the widths tested.
4. The audit and test results (pass/fail with counts).
5. Any remaining known issues, each with the reason and a suggested follow-up.
6. A list of files created or deleted.

Do not return a report until the checklist in Section 40 is satisfied or each unchecked item is explained.

---

## 42. DETAILED PAGE-BY-PAGE ACCEPTANCE CRITERIA

Use these as the definition of "done" for each page. Verify each bullet.

### 42.1 Landing page (`/`)

1. Navbar visible at the top with logo, links, Sign in, Sign up.
2. Hero headline fully visible, not overlapped by the navbar or image.
3. Hero CTAs clickable and navigating correctly.
4. Hero visual loads and does not overflow.
5. Feature cards aligned and equal height.
6. Section headings visible with proper spacing.
7. FAQ items expand and collapse.
8. Footer links work; copyright visible.
9. Scroll anchors land with the heading visible below the navbar.
10. Mobile: stacked layout, hamburger menu works.

### 42.2 Sign in (`/sign-in`)

1. Logo, heading, subtitle visible.
2. Email and password inputs visible with labels and readable placeholder text.
3. Show/hide password button works and does not overlap text.
4. Forgot password link works.
5. Sign in button is full width, readable, and shows loading.
6. Errors appear inline and in a banner.
7. Link to Sign up works.
8. Successful sign in redirects to the dashboard.
9. Autofill does not break text colors.
10. Mobile layout is clean.

### 42.3 Sign up (`/sign-up`)

1. All fields visible and labeled.
2. Password strength indicator visible.
3. Confirm password validation works.
4. Terms checkbox label clickable; links work.
5. Create account button works and shows loading.
6. Duplicate email handled with a clear message.
7. Link to Sign in works.
8. Successful sign up leads to the dashboard or sign in with a success message.
9. Mobile layout is clean.

### 42.4 Dashboard (`/dashboard`)

1. Sidebar and topbar visible; active link highlighted.
2. Greeting and stat cards visible with real or labeled demo data.
3. Quick actions work.
4. Recent lists clickable.
5. Skeletons while loading; error state with retry.
6. Mobile: drawer sidebar works.

### 42.5 Chat (`/chat`)

1. Empty state with suggested prompts.
2. Sending a message shows the user bubble immediately and an assistant response with a typing indicator then text.
3. Citations visible and clickable.
4. Sources panel opens with snippets.
5. Copy/regenerate/feedback actions work.
6. Input stays pinned; textarea grows; Enter sends.
7. Conversation list creates, switches, renames, deletes.
8. Scrolling behavior correct.
9. Errors handled with retry.
10. Mobile: input above the keyboard, drawers for lists/sources.

### 42.6 Documents (`/documents`)

1. List displays with status badges and actions.
2. Upload dropzone works by click and drag.
3. Progress and processing states update.
4. Preview and delete work.
5. Search/sort/filter work.
6. Empty state with upload CTA.
7. Mobile: cards or scrollable table.

### 42.7 Settings (`/settings`)

1. All tabs render.
2. Forms prefilled and saving with feedback.
3. API keys generate and copy.
4. Theme toggle works and persists.
5. Danger zone confirmation modal works.

### 42.8 Admin (`/admin`)

1. Accessible to admins only.
2. Users table works with role changes.
3. Audit log displays.
4. Invite modal works.

### 42.9 Error pages

1. 404 page styled with a link home.
2. Error boundary page with a reload button.
3. 403 page with a link back.

---

## 43. COMPONENT-LEVEL ACCEPTANCE CRITERIA

### 43.1 Navbar

1. Height consistent across pages.
2. No content jump when switching between authenticated and public states.
3. User menu works.
4. Tab order logical.

### 43.2 Sidebar

1. Items have icons and labels aligned.
2. Active, hover, focus states distinct.
3. Collapsing works and persists.
4. Footer area (user, help, sign out) pinned at the bottom.
5. Scrolls internally if needed.

### 43.3 Footer

1. Columns align; links readable; no overlap on mobile.

### 43.4 Cards

1. Equal padding, border, radius; hover only when clickable.

### 43.5 Tables

1. Header readable; cells aligned; long text truncated with tooltip; horizontal scroll contained.

### 43.6 Forms

1. Consistent label/input/help/error spacing (use a `FormField` wrapper).
2. Tab order logical; Enter submits; errors focus the first invalid field.

### 43.7 Chat bubbles

1. Readable colors; wrapping; code blocks scroll; actions visible.

### 43.8 Upload items

1. Name truncates; progress bar visible; cancel/retry buttons clickable.

---

## 44. ADDITIONAL SAFETY NET

1. Add a global `ErrorBoundary` so a single component crash never produces a blank page.
2. Add a global unhandled-rejection logger that shows a toast in development.
3. Add a visible "Backend unreachable" banner when the health check fails, with a retry action.
4. Add a dev-only overlay is NOT necessary; do not ship debug panels.
5. Ensure that disabling JavaScript-based animations never hides content.
6. Ensure every page has meaningful content above the fold within 2 seconds on a normal connection.
7. Ensure `npm run build` output can be served statically and works on refresh at any route.

---

## 45. DEFINITION OF DONE (REPEATED ON PURPOSE)

The task is done only when a reviewer can open the app for the first time, see a professional and fully readable interface, click every visible button and link without a dead end, sign up or sign in, upload a document, ask a question, and receive a cited answer, on both desktop and mobile, without seeing a single overlapping, invisible, clipped, broken, or unclickable element.

Start now. Begin with Phase 0, work through every phase in order, fix everything you find across all folders, verify with the automated audit, and return the final report.
