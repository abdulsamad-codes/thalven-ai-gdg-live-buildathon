(() => {
  const fontLink = document.createElement("link"); fontLink.rel = "stylesheet"; fontLink.href = "https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap&v=20261204"; document.head.append(fontLink);

  const links = [["/", "Overview"], ["/workspace", "Workspace"], ["/knowledge", "Knowledge"], ["/analytics", "Analytics"], ["/settings", "Settings"], ["/security", "Security"], ["/architecture", "Architecture"]];
  const path = location.pathname;
  const active = path === "/sources" ? "/knowledge" : path;
  document.querySelectorAll(".top .nav").forEach((nav) => {
    nav.setAttribute("aria-label", "Main navigation");
    nav.replaceChildren(...links.map(([href, label]) => {
      const a = document.createElement("a"); a.href = href; a.textContent = label;
      if (active === href || (href === "/knowledge" && path === "/sources")) a.setAttribute("aria-current", "page");
      return a;
    }));
  });
  document.querySelectorAll(".top").forEach((top) => {
    if (!top.querySelector(".mobile-nav-toggle")) {
      const menu = document.createElement("button"); menu.className = "secondary mobile-nav-toggle"; menu.type = "button";
      menu.textContent = "Menu"; menu.setAttribute("aria-label", "Toggle navigation"); menu.setAttribute("aria-expanded", "false");
      menu.addEventListener("click", () => { const opened = top.classList.toggle("nav-open"); menu.setAttribute("aria-expanded", String(opened)); });
      top.insertBefore(menu, top.querySelector(".nav"));
    }
    if (!top.querySelector(".command-trigger")) {
      const button = document.createElement("button"); button.className = "secondary command-trigger"; button.type = "button";
      button.textContent = "⌘K"; button.setAttribute("aria-label", "Open navigation command palette"); button.addEventListener("click", openPalette); top.insertBefore(button, top.querySelector(".userbar"));
    }
  });
  if (!document.querySelector("#commandPalette")) {
    const dialog = document.createElement("dialog"); dialog.id = "commandPalette"; dialog.setAttribute("aria-label", "Command palette");
    dialog.innerHTML = '<h2>Navigate Thalven</h2><p class="muted">Choose a workspace view</p><nav class="palette-list"></nav><p class="muted">Press Escape to close</p>';
    const list = dialog.querySelector("nav"); links.forEach(([href, label]) => { const a = document.createElement("a"); a.href = href; a.textContent = `${label}  →`; list.append(a); });
    document.body.append(dialog); dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  }
  function openPalette() { document.querySelector("#commandPalette")?.showModal(); }
  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); openPalette(); }
    if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) { const input = document.querySelector("#question, #overviewQuestion"); if (input) { event.preventDefault(); input.focus(); } }
  });
  const savedTheme = localStorage.getItem("thalven-theme"); if (savedTheme) document.documentElement.dataset.theme = savedTheme;
  const savedScale = localStorage.getItem("thalven-font-scale"); if (savedScale) document.documentElement.dataset.fontScale = savedScale;
  document.querySelectorAll("[data-theme-choice]").forEach((button) => button.addEventListener("click", () => { const theme = button.dataset.themeChoice; document.documentElement.dataset.theme = theme; localStorage.setItem("thalven-theme", theme); }));
  document.querySelectorAll("[data-font-choice]").forEach((select) => { select.value = document.documentElement.dataset.fontScale || "default"; select.addEventListener("change", () => { document.documentElement.dataset.fontScale = select.value; localStorage.setItem("thalven-font-scale", select.value); }); });
  document.querySelectorAll("[data-motion-choice]").forEach((select) => { select.value = localStorage.getItem("thalven-motion") || "subtle"; select.addEventListener("change", () => { document.documentElement.dataset.motion = select.value; localStorage.setItem("thalven-motion", select.value); }); });
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || localStorage.getItem("thalven-motion") === "off") document.documentElement.dataset.motion = "off";
  const core = document.querySelector(".spatial-core"); if (core) { let visible = true; const observer = new IntersectionObserver((entries) => { visible = entries[0].isIntersecting; core.classList.toggle("paused", !visible); }); observer.observe(core); document.addEventListener("visibilitychange", () => core.classList.toggle("paused", document.hidden || !visible)); }
})();
