/* Keep old journal and exam deep links useful when their sections are collapsed. */
(() => {
  function revealHistoryPanel() {
    if (!window.location.hash) return;
    let id;
    try { id = decodeURIComponent(window.location.hash.slice(1)); } catch (_) { return; }
    const target = document.getElementById(id);
    const panel = target?.closest("details[data-history-panel]");
    if (!panel || panel.open) return;
    panel.open = true;
    requestAnimationFrame(() => window.LingoFlowScroll?.reveal(target, {position: "anchor"}));
  }

  window.addEventListener("hashchange", revealHistoryPanel);
  revealHistoryPanel();
})();
