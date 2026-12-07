/* Old lesson links still point to a level fragment without an explicit query. */
(() => {
  function revealLevel() {
    const target = document.querySelectorAll(".spanish-learn-level-body");
    const level = Array.from(target).find(entry => "#" + entry.id === window.location.hash);
    if (!level) return;
    const shelf = level.closest("details[data-spanish-learn-level]");
    if (shelf.open) return;
    shelf.open = true;
    requestAnimationFrame(() => window.LingoFlowScroll?.reveal(level, {position: "anchor"}));
  }

  window.addEventListener("hashchange", revealLevel);
  revealLevel();
})();
