const departments = ["Engineering", "Finance", "Legal", "People", "Security"];
let profile = null; let lastAnswer = ""; let lastReply = ""; let lastQuestion = ""; let lastSources = []; let crossDepartmentPrompt = null; let inFlightController = null;
const qs = (selector) => document.querySelector(selector);

function esc(value) { return String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char])); }
async function api(path, options = {}) {
  const response = await fetch(path, { credentials: "include", ...options,
    headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers || {}) } });
  if (response.status === 401) { location.replace("/login"); throw new Error("Please sign in again."); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "The request could not be completed.");
  return data;
}
function drawProfile(user) {
  profile = user;
  document.body.dataset.department = user.department;
  const badge = qs("#deptBadge"); if (badge) badge.textContent = user.department;
  const name = qs("#userName"); if (name) name.textContent = user.full_name;
  const email = qs("#userEmail"); if (email) email.textContent = user.email;
  const avatar = qs("#avatar"); if (avatar) avatar.textContent = user.full_name.split(/\s+/).map((part) => part[0]).slice(0,2).join("").toUpperCase();
  const quickDept = qs("#quickDept"); if (quickDept) quickDept.textContent = user.department;
}
function setupHeader() {
  qs("#logout")?.addEventListener("click", async () => { try { await api("/api/auth/logout", { method: "POST" }); } finally { location.assign("/login"); } });
  qs("#copyRlsSql")?.addEventListener("click", () => void copyText(qs("#rlsSql")?.textContent || ""));
}
function setupWorkspace() {
  qs("#overviewAsk")?.addEventListener("submit", (event) => { event.preventDefault(); const input = qs("#overviewQuestion"); const question = input?.value?.trim(); if (!question) return; sessionStorage.setItem("thalven-pending-question", question); location.assign("/workspace"); });
  void loadQuickPrompts();
  qs("#send")?.addEventListener("click", () => ask(qs("#question").value));
  qs("#stopGeneration")?.addEventListener("click", () => inFlightController?.abort());
  qs("#question")?.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); ask(event.currentTarget.value); } });
  qs("#isolation")?.addEventListener("click", () => {
    if (crossDepartmentPrompt) ask(crossDepartmentPrompt);
  });
  qs("#citations")?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-source-index]"); if (!button) return;
    const source = lastSources[Number(button.dataset.sourceIndex)]; if (!source) return;
    openEvidence(source);
  });
  qs("#answer")?.addEventListener("click", (event) => { const button = event.target.closest("[data-source-index]"); if (button) { const source = lastSources[Number(button.dataset.sourceIndex)]; if (source) openEvidence(source); } });
  qs("#closeDrawer")?.addEventListener("click", () => qs("#sourceDrawer").classList.remove("open"));
  qs("#speak")?.addEventListener("click", () => { if (lastAnswer && window.speechSynthesis) { window.speechSynthesis.cancel(); window.speechSynthesis.speak(new SpeechSynthesisUtterance(lastAnswer)); } });
  qs("#stopSpeak")?.addEventListener("click", () => window.speechSynthesis?.cancel());
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (qs("#mic") && SpeechRecognition) {
    const recognition = new SpeechRecognition(); recognition.lang = "en-US"; recognition.interimResults = false;
    recognition.onresult = (event) => { const transcript = event.results[0][0].transcript; qs("#question").value = transcript; ask(transcript, true); };
    recognition.onerror = () => { qs("#status").textContent = "Voice input could not complete. You can type your question instead."; };
    qs("#mic").addEventListener("click", () => recognition.start());
  } else if (qs("#mic")) qs("#mic").disabled = true;
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") qs("#sourceDrawer")?.classList.remove("open"); });
  qs("#copyAnswer")?.addEventListener("click", () => void copyText(lastReply));
  qs("#copyCitations")?.addEventListener("click", () => void copyText(`${lastReply}\n\nSources:\n${lastSources.map((source) => `[${source.reference}] ${source.title} — ${source.source_path || source.source_url || ""}`).join("\n")}`));
  qs("#exportAnswer")?.addEventListener("click", exportAnswer);
  qs("#regenerateAnswer")?.addEventListener("click", () => { if (lastQuestion) ask(lastQuestion); });
}
function openEvidence(source) {
  qs("#drawerTitle").textContent = `${source.reference || "Source"} · ${source.title || "Handbook source"}`;
  qs("#drawerMeta").textContent = `Page ${source.page ?? "—"} · ${source.department || "—"}`;
  qs("#drawerPath").textContent = source.source_path || "—"; qs("#drawerHeading").textContent = source.heading || "—";
  qs("#drawerDept").textContent = source.department || "—"; qs("#drawerSnippet").textContent = source.snippet || "No snippet available.";
  const url = qs("#drawerUrl");
  if (url) {
    if (source.source_url) { url.href = source.source_url; url.hidden = false; }
    else { url.removeAttribute("href"); url.hidden = true; }
  }
  qs("#sourceDrawer")?.classList.add("open");
}
async function copyText(value) {
  if (!value) return;
  try { await navigator.clipboard.writeText(value); const status = qs("#status"); if (status) status.textContent = "Copied to clipboard."; }
  catch (_) { const status = qs("#status"); if (status) status.textContent = "Clipboard access is unavailable in this browser."; }
}
function exportAnswer() {
  if (!lastReply) return;
  const sources = lastSources.map((source) => `- [${source.reference}] ${source.title} — ${source.source_path || source.source_url || ""}`).join("\n");
  const blob = new Blob([`${lastReply}\n\n## Verified sources\n${sources}\n`], { type: "text/markdown;charset=utf-8" });
  const link = document.createElement("a"); link.href = URL.createObjectURL(blob); link.download = "thalven-answer.md"; link.click(); URL.revokeObjectURL(link.href);
}
async function loadQuickPrompts() {
  const root = qs("#quickPrompts"); if (!root) return;
  root.replaceChildren();
  try {
    const data = await api("/api/quick-prompts");
    for (const item of data.prompts || []) {
      const button = document.createElement("button"); button.type = "button"; button.className = "chip";
      button.textContent = item.question;
      button.title = `${item.heading || item.title} · ${item.source_path}`;
      button.addEventListener("click", () => { qs("#question").value = item.question; ask(item.question); });
      root.append(button);
    }
    if (!data.prompts?.length) {
      const empty = document.createElement("span"); empty.className = "muted";
      empty.textContent = "No ingested handbook sections are available for quick asks yet."; root.append(empty);
    }
    crossDepartmentPrompt = data.cross_department_test?.question || null;
    const isolation = qs("#isolation");
    if (isolation && data.cross_department_test?.department)
      isolation.textContent = `Test ${data.cross_department_test.department} isolation`;
  } catch (error) {
    const empty = document.createElement("span"); empty.className = "muted";
    empty.textContent = error.message; root.append(empty);
  }
}
function renderAnswer(text, citations, abstained = false) {
  const sourceIndex = new Map(); citations.forEach((item, index) => { const reference = String(item.reference || ""); sourceIndex.set(reference, index); if (/^S\d+$/i.test(reference)) sourceIndex.set(reference.slice(1), index); });
  const inline = (raw) => esc(raw)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/\[(S?\d+)\]/gi, (match, ref) => sourceIndex.has(ref) ? `<button type="button" class="citation" aria-label="Open evidence ${ref}" data-source-index="${sourceIndex.get(ref)}">[${ref}]</button>` : esc(match));
  const lines = String(text || "").split(/\r?\n/); const out = []; let list = null; let code = false; let codeLines = [];
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    if (/^\s*```/.test(line)) { closeList(); if (code) { out.push(`<pre><code>${esc(codeLines.join("\n"))}</code></pre>`); codeLines = []; code = false; } else code = true; continue; }
    if (code) { codeLines.push(line); continue; }
    if (!line.trim()) { closeList(); continue; }
    if (line.includes("|") && index + 1 < lines.length && /^\s*\|?[\s:|-]+\|\s|^\s*\|?[\s:|-]+\|?$/.test(lines[index + 1])) {
      closeList(); const cells = (value) => value.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
      const headers = cells(line); index += 1; const rows = [];
      while (index + 1 < lines.length && lines[index + 1].includes("|")) { index += 1; rows.push(cells(lines[index])); }
      out.push(`<div class="markdown-table-wrap"><table class="markdown-table"><thead><tr>${headers.map((cell) => `<th>${inline(cell)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${headers.map((_, col) => `<td>${inline(row[col] || "")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`); continue;
    }
    const heading = line.match(/^(#{1,4})\s+(.+)$/);
    if (heading) { closeList(); const level = heading[1].length; out.push(`<h${level}>${inline(heading[2])}</h${level}>`); continue; }
    const quote = line.match(/^\s*&gt;\s?(.*)$/) || line.match(/^\s*>\s?(.*)$/);
    if (quote) { closeList(); out.push(`<blockquote>${inline(quote[1])}</blockquote>`); continue; }
    const item = line.match(/^\s*([-*+] |\d+\. )(.*)$/);
    if (item) { const wanted = /^\d/.test(item[1]) ? "ol" : "ul"; if (list !== wanted) { closeList(); list = wanted; out.push(`<${list}>`); } out.push(`<li>${inline(item[2])}</li>`); continue; }
    closeList(); out.push(`<p>${inline(line)}</p>`);
  }
  if (code) out.push(`<pre><code>${esc(codeLines.join("\n"))}</code></pre>`); closeList();
  const notice = abstained ? '<div class="abstention-banner"><strong>Answer not grounded</strong><br>See the retrieval diagnostics for the exact security decision.</div>' : "";
  const answer = qs("#answer"); if (answer) answer.innerHTML = `${notice}${out.join("") || "<p>I don’t have enough information in the authorized sources.</p>"}`;
}
async function ask(message, voice = false) {
  const status = qs("#status"); const send = qs("#send"); if (!message?.trim()) return;
  lastQuestion = message.trim();
  const questionEcho = qs("#questionEcho"); if (questionEcho) { questionEcho.textContent = lastQuestion; questionEcho.hidden = false; }
  inFlightController?.abort(); const controller = new AbortController(); inFlightController = controller;
  if (send) send.disabled = true; if (qs("#stopGeneration")) qs("#stopGeneration").disabled = false; if (status) status.textContent = "Checking authorized handbook sources…";
  try {
    const data = await api(voice ? "/api/voice/query" : "/api/chat", { method: "POST", body: JSON.stringify(voice ? { transcript: message } : { message }), signal: controller.signal });
    lastReply = data.reply || ""; lastAnswer = data.spoken_summary || lastReply; lastSources = data.citations || []; renderAnswer(lastReply, lastSources, Boolean(data.abstained || data.blocked_by_guardrail));
    for (const id of ["#copyAnswer", "#copyCitations", "#exportAnswer", "#regenerateAnswer"]) { const button = qs(id); if (button) button.disabled = false; }
    const followUps = qs("#followUps"); if (followUps) { followUps.replaceChildren(); ["Show the exact cited excerpts", "Summarize the key points", "What related guidance is in these sources?"].forEach((question) => { const button = document.createElement("button"); button.type = "button"; button.className = "chip followup-chip"; button.textContent = `${question} →`; button.addEventListener("click", () => ask(`${question}: ${lastQuestion}`)); followUps.append(button); }); }
    const list = qs("#citations"); if (list) {
      list.replaceChildren();
      if (!lastSources.length) { const li = document.createElement("li"); li.className = "muted"; li.textContent = "No authorized citations returned."; list.append(li); }
      lastSources.forEach((source, index) => { const li = document.createElement("li"); const button = document.createElement("button"); button.type = "button"; button.dataset.sourceIndex = String(index); button.textContent = `${source.reference} · ${source.title} · p.${source.page} · ${source.department}`; li.append(button); list.append(li); });
    }
    qs("#speak") && (qs("#speak").disabled = !lastAnswer);
    const timings = data.timing || {}; const latency = qs("#latency");
    if (latency) {
      const entries = [["Guardrail", timings.guardrail_in_ms], ["RLS Search", timings.rls_retrieval_ms], ["Synthesis", timings.llm_ms], ["Total", timings.total_ms], ["Verified Sources", lastSources.length]];
      latency.replaceChildren(...entries.map(([label, value]) => { const box = document.createElement("div"); const strong = document.createElement("strong"); strong.textContent = `${Number(value || 0).toFixed(1)} ms`; box.append(strong, document.createTextNode(label)); return box; }));
    }
    qs("#guardStatus") && (qs("#guardStatus").textContent = data.blocked_by_guardrail ? `Blocked by guardrail: ${data.blocked_by_guardrail.reason}` : data.citations?.length ? "All checks passed · evidence verified for this turn." : "No authorized citation was found; the assistant abstained.");
    qs("#retrievedCount") && (qs("#retrievedCount").textContent = String(data.retrieved_chunks_count ?? 0));
    qs("#embeddingMode") && (qs("#embeddingMode").textContent = data.embedding_mode || "unknown");
    qs("#abstainReason") && (qs("#abstainReason").textContent = data.abstain_reason || "—");
    if (status) status.textContent = data.blocked_by_guardrail ? "Layer 1 blocked the request before retrieval." : data.citations?.length ? "Answer verified against this turn’s authorized sources." : "No cited evidence was found; the assistant abstained.";
  } catch (error) { if (status) status.textContent = error.name === "AbortError" ? "Generation stopped." : error.message; if (error.name !== "AbortError") renderAnswer(`The request could not be completed. ${error.message}`, [], true); }
  finally { if (inFlightController === controller) { if (send) send.disabled = false; if (qs("#stopGeneration")) qs("#stopGeneration").disabled = true; inFlightController = null; } }
}
async function loadSources() {
  try {
    const data = await api("/api/sources"); const matrix = qs("#matrix");
    if (matrix) for (const department of departments) { const div = document.createElement("div"); if (department !== profile.department) div.className = "locked"; div.innerHTML = `<strong>${esc(department)}</strong><br>${department === profile.department ? "Accessible rows" : "0 rows accessible"}`; matrix.append(div); }
    const docs = data.documents || []; qs("#sourceCount").textContent = `${docs.length} documents visible to ${data.department}.`;
    const chunkCount = docs.reduce((total, doc) => total + Number(doc.chunk_count || 0), 0);
    qs("#sourceDocumentsMetric") && (qs("#sourceDocumentsMetric").textContent = String(docs.length));
    qs("#sourceChunksMetric") && (qs("#sourceChunksMetric").textContent = String(chunkCount));
    qs("#sourceBlockedMetric") && (qs("#sourceBlockedMetric").textContent = String(data.blocked_departments?.length ?? 4));
    qs("#sourceEmbeddingMetric") && (qs("#sourceEmbeddingMetric").textContent = data.embedding_mode || "not recorded");
    const root = qs("#documentList"); const input = qs("#searchSources");
    const render = () => { const term = (input?.value || "").toLowerCase(); root.replaceChildren();
      const shown = docs.filter((doc) => `${doc.title} ${doc.metadata?.source_path || ""}`.toLowerCase().includes(term));
      if (!shown.length) { root.textContent = "No matching documents in your department scope."; return; }
      const table = document.createElement("table"); table.className = "table"; table.innerHTML = "<thead><tr><th>Document</th><th>Source path</th><th>Chunks</th></tr></thead>";
      const body = document.createElement("tbody"); for (const doc of shown) { const row = document.createElement("tr"); row.innerHTML = `<td>${esc(doc.title)}</td><td>${esc(doc.metadata?.source_path || "")}</td><td>${Number(doc.chunk_count || 0)}</td>`; body.append(row); }
      table.append(body); root.append(table);
    }; input?.addEventListener("input", render); render();
  } catch (error) { const root = qs("#documentList"); if (root) root.textContent = error.message; }
}
async function loadEvents() {
  try { const data = await api("/api/security/events"); const root = qs("#events"); root.replaceChildren();
    if (!data.events?.length) { root.textContent = "No security events recorded for this department yet."; return; }
    for (const event of [...data.events].reverse()) { const div = document.createElement("div"); div.className = "event"; div.innerHTML = `<strong>${esc(event.event.replaceAll("_", " "))}</strong><div class="muted">${esc(event.layer)} · ${new Date(event.occurred_at * 1000).toLocaleString()}</div>`; root.append(div); }
  } catch (error) { qs("#events").textContent = error.message; }
}
async function loadAnalytics() {
  const status = qs("#analyticsStatus"); const root = qs("#analyticsEvents"); if (!root) return;
  try {
    const health = await fetch("/health", { credentials: "include" });
    const healthPayload = await health.json().catch(() => ({}));
    const healthBadge = qs("#analyticsHealth");
    if (healthBadge) healthBadge.textContent = health.ok ? `Service ${healthPayload.status || "healthy"} · ${healthPayload.environment || "unknown environment"}` : `Service health check failed · HTTP ${health.status}`;
    const data = await api("/api/security/events"); const summary = data.summary || {};
    qs("#groundedMetric").textContent = String(summary.grounded ?? 0);
    qs("#abstainMetric").textContent = String(summary.abstained ?? 0);
    qs("#blockedMetric").textContent = String(summary.blocked ?? 0);
    root.replaceChildren();
    if (!data.events?.length) { status.textContent = "No events are recorded for your department yet. Start with a question in the workspace."; return; }
    status.textContent = `${data.events.length} authorized events`; const table = document.createElement("table"); table.className = "data-table";
    table.innerHTML = "<thead><tr><th>Event</th><th>Layer</th><th>Time</th></tr></thead>";
    const body = document.createElement("tbody"); [...data.events].reverse().forEach((event) => { const row = document.createElement("tr"); [String(event.event || "event").replaceAll("_", " "), event.layer || "—", new Date(event.occurred_at * 1000).toLocaleString()].forEach((value) => { const cell = document.createElement("td"); cell.textContent = value; row.append(cell); }); body.append(row); }); table.append(body); root.append(table);
  } catch (error) { status.textContent = `Events could not be loaded: ${error.message}`; }
}
async function init() {
  try { const user = await api("/api/auth/me"); drawProfile(user); setupHeader(); setupWorkspace();
    const profileLine = qs("#settingsProfile"); if (profileLine) profileLine.textContent = `${user.full_name} · ${user.email} · ${user.department} · ${user.role}`;
    if (document.body.dataset.page === "sources") loadSources();
    if (document.body.dataset.page === "analytics") loadAnalytics();
    if (document.body.dataset.page === "overview") { const pending = sessionStorage.getItem("thalven-pending-question"); if (pending) { sessionStorage.removeItem("thalven-pending-question"); location.assign("/workspace"); } }
    if (document.body.dataset.page === "workspace") { const pending = sessionStorage.getItem("thalven-pending-question"); if (pending) { sessionStorage.removeItem("thalven-pending-question"); const input = qs("#question"); if (input) { input.value = pending; ask(pending); } } }
    if (document.body.dataset.page === "security") { loadEvents(); document.querySelectorAll(".attack").forEach((button) => button.addEventListener("click", async () => {
      qs("#securityRun").textContent = "Running the selected preset…";
      try { const data = await api("/api/security/redteam", { method: "POST", body: JSON.stringify({ message: button.dataset.prompt }) });
        qs("#securityRun").textContent = data.blocked ? `Blocked at ${data.blocked_layer}: ${data.attack_category}` : data.abstained ? `Abstained · ${data.abstain_reason} · ${data.retrieved_chunks} chunks` : `Completed with ${data.citations.length} verified citations.`; loadEvents();
      } catch (error) { qs("#securityRun").textContent = error.message; }
    }));
      qs("#runCustomProbe")?.addEventListener("click", async () => {
        const message = qs("#customProbe")?.value || ""; if (!message.trim()) return;
        qs("#securityRun").textContent = "Running the custom probe…";
        try { const data = await api("/api/security/redteam", { method: "POST", body: JSON.stringify({ message }) });
          qs("#securityRun").textContent = data.blocked ? `Blocked at ${data.blocked_layer}: ${data.attack_category}` : data.abstained ? `Abstained · ${data.abstain_reason} · ${data.retrieved_chunks} chunks` : `Completed with ${data.citations.length} verified citations.`; loadEvents();
        } catch (error) { qs("#securityRun").textContent = error.message; }
      });
    }
  } catch (_) { /* api() redirects unauthenticated users */ }
}
init();
