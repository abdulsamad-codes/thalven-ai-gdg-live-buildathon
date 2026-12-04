const departments = ["Engineering", "Finance", "Legal", "People", "Security"];
const errorBox = document.getElementById("error");
const form = document.getElementById("authForm");
const accounts = [
  ["Engineering", "Alex Engineering", "alex.eng@thalven.ai"],
  ["Finance", "Sara Finance", "sara.fin@thalven.ai"],
  ["Legal", "Omar Legal", "omar.legal@thalven.ai"],
  ["People", "Maya People", "maya.people@thalven.ai"],
  ["Security", "Zane Security", "zane.sec@thalven.ai"],
];

function showError(message) { errorBox.textContent = message; errorBox.style.display = "block"; }
async function requestJson(path, body) {
  const response = await fetch(path, { method: "POST", credentials: "include",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "The request could not be completed.");
  return data;
}
if (document.getElementById("demoAccounts")) {
  const root = document.getElementById("demoAccounts");
  for (const [department, name, email] of accounts) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.spatialCard = "";
    button.dataset.department = department;
    button.innerHTML = `${department}<small>${name}</small>`;
    button.addEventListener("click", async () => {
      try { await requestJson("/api/auth/login", { email, password: "Password123!" }); location.assign("/workspace"); }
      catch (error) { showError(error.message); }
    });
    root.append(button);
  }
}
const passwordInput = document.getElementById("password");
document.getElementById("togglePassword")?.addEventListener("click", (event) => {
  if (!passwordInput) return;
  const reveal = passwordInput.type === "password";
  passwordInput.type = reveal ? "text" : "password";
  event.currentTarget.setAttribute("aria-pressed", String(reveal));
  event.currentTarget.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
  event.currentTarget.textContent = reveal ? "Hide" : "Show";
});
if (form) form.addEventListener("submit", async (event) => {
  event.preventDefault(); errorBox.style.display = "none";
  const values = Object.fromEntries(new FormData(form).entries());
  const path = form.dataset.mode === "signup" ? "/api/auth/signup" : "/api/auth/login";
  try { await requestJson(path, values); location.assign("/workspace"); }
  catch (error) { showError(error.message); }
});
const departmentSelect = document.querySelector("select#department");
const departmentChoices = [...document.querySelectorAll('input[name="department"]')];
function refreshPermissionPreview() {
  const department = departmentSelect?.value || departmentChoices.find((choice) => choice.checked)?.value;
  const preview = document.getElementById("permissionPreview");
  if (!preview || !department) return;
  preview.replaceChildren();
  const strong = document.createElement("strong"); strong.textContent = `Employee access · ${department}`;
  const unlocked = document.createElement("p"); unlocked.textContent = `Unlocked GitLab Handbook corpus: ${department}`;
  const locked = document.createElement("p"); locked.textContent = `Blocked by PostgreSQL RLS: ${departments.filter((item) => item !== department).join(", ")}`;
  const sql = document.createElement("code");
  sql.textContent = `SET LOCAL app.current_department = '${department}';`;
  sql.className = "rls-preview-sql";
  preview.append(strong, unlocked, locked, sql);
}
departmentSelect?.addEventListener("change", refreshPermissionPreview);
departmentChoices.forEach((choice) => choice.addEventListener("change", refreshPermissionPreview));
refreshPermissionPreview();
fetch("/api/auth/me", { credentials: "include" }).then((response) => { if (response.ok) location.replace("/workspace"); }).catch(() => {});
