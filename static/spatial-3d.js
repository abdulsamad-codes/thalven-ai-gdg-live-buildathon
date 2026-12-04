(() => {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  document.querySelectorAll("[data-spatial-card]").forEach((card) => {
    if (reduced || !matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    let frame = 0;
    card.addEventListener("pointermove", (event) => {
      const box = card.getBoundingClientRect();
      const x = Math.max(0, Math.min(1, (event.clientX - box.left) / box.width));
      const y = Math.max(0, Math.min(1, (event.clientY - box.top) / box.height));
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        card.style.setProperty("--spot-x", `${x * 100}%`);
        card.style.setProperty("--spot-y", `${y * 100}%`);
        card.style.setProperty("--tilt-x", `${(0.5 - y) * 7}deg`);
        card.style.setProperty("--tilt-y", `${(x - 0.5) * 7}deg`);
      });
    });
    card.addEventListener("pointerleave", () => {
      card.style.setProperty("--tilt-x", "0deg"); card.style.setProperty("--tilt-y", "0deg");
    });
  });
  document.querySelectorAll(".vault-3d-stage").forEach((stage) => {
    if (reduced) return;
    let frame = 0;
    stage.addEventListener("pointermove", (event) => {
      const box = stage.getBoundingClientRect();
      const x = (event.clientX - box.left) / box.width - 0.5;
      const y = (event.clientY - box.top) / box.height - 0.5;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        stage.style.setProperty("--orbit-x", `${-y * 14}deg`);
        stage.style.setProperty("--orbit-y", `${x * 18}deg`);
      });
    });
    stage.addEventListener("pointerleave", () => {
      stage.style.setProperty("--orbit-x", "0deg"); stage.style.setProperty("--orbit-y", "0deg");
    });
  });
})();
