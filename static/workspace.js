const departments = ["Engineering", "Finance", "Legal", "People", "Security"];
let profile = null; let lastAnswer = ""; let lastSources = []; let crossDepartmentPrompt = null;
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
  qs("#logout")?.addEventListener("click", async () => { await api("/api/auth/logout", { method: "POST" }); location.assign("/login"); });
}
function setupWorkspace() {
  void loadQuickPrompts();
  qs("#send")?.addEventListener("click", () => ask(qs("#question").value));
  qs("#question")?.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); ask(event.currentTarget.value); } });
  qs("#isolation")?.addEventListener("click", () => {
    if (crossDepartmentPrompt) ask(crossDepartmentPrompt);
  });
  qs("#citations")?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-source-index]"); if (!button) return;
    const source = lastSources[Number(button.dataset.sourceIndex)]; if (!source) return;
    qs("#drawerTitle").textContent = `${source.reference || "Source"} · ${source.title}`;
    qs("#drawerMeta").textContent = `Page ${source.page} · ${source.department}`;
    qs("#drawerPath").textContent = source.source_path || "—";
    qs("#drawerHeading").textContent = source.heading || "—";
    qs("#drawerDept").textContent = source.department || "—";
    qs("#drawerSnippet").textContent = source.snippet || "No snippet available.";
    const url = qs("#drawerUrl"); url.href = source.source_url || "#";
    qs("#sourceDrawer").classList.add("open");
  });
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
  qs("#citations")?.addEventListener("click", (event) => {
    const link = event.target.closest("a[data-source-index]"); if (!link) return;
    event.preventDefault(); const source = lastSources[Number(link.dataset.sourceIndex)]; if (!source) return;
    qs("#drawerTitle").textContent = `${source.reference} · ${source.title}`;
    qs("#drawerMeta").textContent = `Page ${source.page} · ${source.department}`;
    qs("#drawerPath").textContent = source.source_path || "—"; qs("#drawerHeading").textContent = source.heading || "—";
    qs("#drawerDept").textContent = source.department || "—"; qs("#drawerSnippet").textContent = source.snippet || "No snippet available.";
    qs("#drawerUrl").href = source.source_url || "#"; qs("#sourceDrawer").classList.add("open");
  });
}
async function loadQuickPrompts() {
  const root = qs("#quickPrompts"); if (!root) return;
  root.replaceChildren();
  try {
    const data = await api("/api/quick-prompts");
    for (const item of data.prompts || []) {
      const button = document.createElement("button"); button.className = "chip";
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
function renderAnswer(text, citations) {
  const sourceIndex = new Map(citations.map((item, index) => [item.reference, index]));
  let html = esc(text).replace(/\[(S\d+)\]/g, (match, ref) => sourceIndex.has(ref) ? `<button class="citation" data-source-index="${sourceIndex.get(ref)}">${ref}</button>` : esc(match));
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>");
  qs("#answer").innerHTML = html || "I don’t have enough information in the authorized sources.";
}
async function ask(message, voice = false) {
  const status = qs("#status"); const send = qs("#send"); if (!message?.trim()) return;
  if (send) send.disabled = true; if (status) status.textContent = "Checking authorized handbook sources…";
  try {
    const data = await api(voice ? "/api/voice/query" : "/api/chat", { method: "POST", body: JSON.stringify(voice ? { transcript: message } : { message }) });
    lastAnswer = data.spoken_summary || data.reply; lastSources = data.citations || []; renderAnswer(data.reply, lastSources);
    const list = qs("#citations"); if (list) {
      list.replaceChildren();
      if (!lastSources.length) { const li = document.createElement("li"); li.className = "muted"; li.textContent = "No authorized citations returned."; list.append(li); }
      lastSources.forEach((source, index) => { const li = document.createElement("li"); const button = document.createElement("button"); button.dataset.sourceIndex = String(index); button.textContent = `${source.reference} · ${source.title} · p.${source.page} · ${source.department}`; li.append(button); list.append(li); });
    }
    qs("#speak") && (qs("#speak").disabled = !lastAnswer);
    const timings = data.timing || {}; const latency = qs("#latency");
    if (latency) {
      const entries = [["Layer 1 Guardrail", timings.guardrail_in_ms], ["PostgreSQL RLS", timings.rls_retrieval_ms], ["Model", timings.llm_ms], ["Layer 3 Citation Check", timings.guardrail_out_ms], ["Total", timings.total_ms]];
      latency.replaceChildren(...entries.map(([label, value]) => { const box = document.createElement("div"); const strong = document.createElement("strong"); strong.textContent = `${Number(value || 0).toFixed(1)} ms`; box.append(strong, document.createTextNode(label)); return box; }));
    }
    qs("#guardStatus") && (qs("#guardStatus").textContent = data.blocked_by_guardrail ? `Blocked by guardrail: ${data.blocked_by_guardrail.reason}` : data.citations?.length ? "All checks passed · evidence verified for this turn." : "No authorized citation was found; the assistant abstained.");
    qs("#retrievedCount") && (qs("#retrievedCount").textContent = String(data.retrieved_chunks_count ?? 0));
    qs("#embeddingMode") && (qs("#embeddingMode").textContent = data.embedding_mode || "unknown");
    qs("#abstainReason") && (qs("#abstainReason").textContent = data.abstain_reason || "—");
    if (status) status.textContent = data.blocked_by_guardrail ? "Layer 1 blocked the request before retrieval." : data.citations?.length ? "Answer verified against this turn’s authorized sources." : "No cited evidence was found; the assistant abstained.";
  } catch (error) { if (status) status.textContent = error.message; }
  finally { if (send) send.disabled = false; }
}
async function loadSources() {
  try {
    const data = await api("/api/sources"); const matrix = qs("#matrix");
    if (matrix) for (const department of departments) { const div = document.createElement("div"); if (department !== profile.department) div.className = "locked"; div.innerHTML = `<strong>${esc(department)}</strong><br>${department === profile.department ? "Accessible rows" : "0 rows accessible"}`; matrix.append(div); }
    const docs = data.documents || []; qs("#sourceCount").textContent = `${docs.length} documents visible to ${data.department}.`;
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
async function init() {
  try { const user = await api("/api/auth/me"); drawProfile(user); setupHeader(); setupWorkspace();
    if (document.body.dataset.page === "sources") loadSources();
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
