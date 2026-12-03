const msgInput = document.getElementById("msgInput");
const replyBox = document.getElementById("replyBox");
const citationList = document.getElementById("citationList");
const status = document.getElementById("status");
const identityBadge = document.getElementById("identityBadge");
const sendBtn = document.getElementById("sendBtn");
const micBtn = document.getElementById("micBtn");
const speakBtn = document.getElementById("ttsPlayBtn");
let token = "";
let spokenSummary = "";

async function establishSession() {
  const response = await fetch("/api/demo/session", { method: "POST" });
  if (!response.ok) throw new Error("Could not establish the demo session.");
  const session = await response.json();
  await verifyAndSetToken(session.access_token);
}

async function verifyAndSetToken(candidate) {
  const response = await fetch("/api/session", { headers: { Authorization: `Bearer ${candidate}` } });
  if (!response.ok) throw new Error("That signed token is invalid or expired.");
  const identity = await response.json();
  token = candidate;
  identityBadge.textContent = `Signed demo identity · ${identity.department} · ${identity.role}`;
}

function updateSecurity(result) {
  const trace = result.security_trace || {};
  document.getElementById("badgeL1").textContent = `Input screening: ${trace.input_guard_passed ? "passed" : "blocked"}`;
  document.getElementById("badgeL2").textContent = `Department access: ${trace.rbac_department || "signed session"}`;
  document.getElementById("badgeL3").textContent = `Citations: ${trace.output_guard_passed ? "verified" : "abstained"}`;
}

async function ask(message, voice = false) {
  const text = message.trim();
  if (!text || !token) return;
  sendBtn.disabled = true;
  status.textContent = "Checking authorized handbook sources…";
  try {
    const response = await fetch(voice ? "/api/voice/query" : "/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify(voice ? { transcript: text } : { message: text }),
    });
    if (!response.ok) throw new Error("The request could not be completed.");
    const result = await response.json();
    replyBox.textContent = result.reply || "";
    spokenSummary = result.spoken_summary || "";
    speakBtn.disabled = !spokenSummary;
    citationList.replaceChildren();
    for (const citation of result.citations || []) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.textContent = `${citation.title} · page ${citation.page} · ${citation.department}`;
      link.href = citation.source_url || "#";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      item.append(link);
      if (citation.source_path) item.append(document.createTextNode(` (${citation.source_path})`));
      citationList.append(item);
    }
    updateSecurity(result);
    status.textContent = result.citations?.length ? "Answer verified against this turn's authorized sources." : "No cited evidence was found; the assistant abstained.";
  } catch (error) {
    status.textContent = error.message || "Request failed.";
  } finally {
    sendBtn.disabled = false;
  }
}

sendBtn.addEventListener("click", () => ask(msgInput.value));
msgInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); ask(msgInput.value); }
});
document.querySelectorAll(".chip").forEach((button) => button.addEventListener("click", () => {
  msgInput.value = button.dataset.prompt || "";
  ask(msgInput.value);
}));

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition) {
  const recognition = new SpeechRecognition();
  recognition.lang = "en-US";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;
  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    msgInput.value = transcript;
    ask(transcript, true);
  };
  recognition.onerror = () => { status.textContent = "Voice recognition could not complete. You can type your question instead."; };
  recognition.onend = () => micBtn.setAttribute("aria-pressed", "false");
  micBtn.addEventListener("click", () => {
    micBtn.setAttribute("aria-pressed", "true");
    status.textContent = "Listening…";
    recognition.start();
  });
} else {
  micBtn.disabled = true;
  micBtn.title = "Voice recognition is not available in this browser.";
}

speakBtn.addEventListener("click", () => {
  if (!window.speechSynthesis || !spokenSummary) return;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(new SpeechSynthesisUtterance(spokenSummary));
});
document.getElementById("ttsStopBtn").addEventListener("click", () => window.speechSynthesis?.cancel());
document.getElementById("applyTokenBtn").addEventListener("click", async () => {
  const field = document.getElementById("signedToken");
  try {
    await verifyAndSetToken(field.value.trim());
    field.value = "";
    status.textContent = "Verified signed identity is active.";
  } catch (error) {
    status.textContent = error.message;
  }
});
establishSession().catch((error) => {
  identityBadge.textContent = "Secure demo session unavailable";
  status.textContent = error.message;
  sendBtn.disabled = true;
  micBtn.disabled = true;
});
