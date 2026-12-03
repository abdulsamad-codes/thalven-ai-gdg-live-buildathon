const roleSelect = document.getElementById("roleSelect");
const docList = document.getElementById("docList");
const msgInput = document.getElementById("msgInput");
const rxInput = document.getElementById("rxInput");
const sampleInput = document.getElementById("sampleInput");
const replyBox = document.getElementById("replyBox");
const regexBox = document.getElementById("regexBox");
const badgeL1 = document.getElementById("badgeL1");
const badgeL2 = document.getElementById("badgeL2");
const badgeL3 = document.getElementById("badgeL3");

let lastSpokenSummary = "";

async function loadDocuments() {
  const role = roleSelect.value;
  const res = await fetch(`/api/documents?role=${encodeURIComponent(role)}`);
  const data = await res.json();
  docList.innerHTML = "";
  for (const doc of data.documents || []) {
    const li = document.createElement("li");
    li.className = `doc-item ${doc.unlocked ? "unlocked" : "locked"}`;
    li.textContent = `${doc.unlocked ? "[Unlocked]" : "[Restricted]"} ${doc.title}`;
    docList.appendChild(li);
  }
}

function updateTrace(trace, blocked) {
  if (!trace) return;
  badgeL1.textContent = `L1 Input Guard: ${trace.input_guard_passed ? "PASS" : "BLOCKED"}`;
  badgeL1.className = `badge ${trace.input_guard_passed ? "ok" : "blocked"}`;

  const quarantined = (trace.blocked_injection_chunks || []).length;
  badgeL2.textContent = `L2 RBAC (${trace.retrieved_chunk_ids.length} chunks, ${quarantined} quarantined)`;
  badgeL2.className = `badge ${quarantined > 0 ? "warn" : "ok"}`;

  badgeL3.textContent = `L3 Citation & PII: ${trace.output_guard_passed && !blocked ? "VERIFIED" : "SANITIZED"}`;
  badgeL3.className = `badge ${trace.output_guard_passed ? "ok" : "warn"}`;
}

async function sendQuery() {
  const payload = {
    message: msgInput.value.trim() || "What is the tuition fee?",
    role: roleSelect.value,
    regex_pattern: rxInput.value.trim() || null,
    regex_samples: sampleInput.value ? [sampleInput.value] : [],
  };
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  replyBox.textContent = data.reply || "";
  lastSpokenSummary = data.spoken_summary || data.reply || "";
  regexBox.textContent = JSON.stringify(
    { extracted_entities: data.extracted_entities, regex_validation: data.regex_validation },
    null,
    2
  );
  updateTrace(data.security_trace, data.blocked);
}

document.getElementById("sendBtn").addEventListener("click", sendQuery);
roleSelect.addEventListener("change", loadDocuments);

document.querySelectorAll(".chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    msgInput.value = btn.dataset.prompt || "";
    sendQuery();
  });
});

document.getElementById("ingestForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = document.getElementById("fileInput").files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  form.append("allowed_roles", document.getElementById("uploadRoles").value);
  await fetch("/api/ingest", { method: "POST", body: form });
  await loadDocuments();
});

// Bidirectional Voice: Web Speech API STT + TTS controls
const micBtn = document.getElementById("micBtn");
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition) {
  const rec = new SpeechRecognition();
  rec.lang = "en-US";
  rec.onresult = (evt) => {
    msgInput.value = evt.results[0][0].transcript;
    micBtn.setAttribute("aria-pressed", "false");
    sendQuery();
  };
  micBtn.addEventListener("click", () => {
    micBtn.setAttribute("aria-pressed", "true");
    rec.start();
  });
}

document.getElementById("ttsPlayBtn").addEventListener("click", () => {
  if (!window.speechSynthesis || !lastSpokenSummary) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(lastSpokenSummary);
  utter.rate = parseFloat(document.getElementById("ttsRate").value || "1.0");
  window.speechSynthesis.speak(utter);
});
document.getElementById("ttsPauseBtn").addEventListener("click", () => window.speechSynthesis?.pause());
document.getElementById("ttsStopBtn").addEventListener("click", () => window.speechSynthesis?.cancel());

loadDocuments();
