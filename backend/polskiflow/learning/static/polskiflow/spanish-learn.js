/* Translate old fragment-only links to their server-rendered sections. */
(() => {
  function revealSection() {
    const url = new URL(window.location.href);
    const level = /^#study-level-(A1|A2|B1)$/.exec(url.hash)?.[1];
    if (level && url.pathname === "/learn/") {
      const shelf = document.querySelector("details[data-spanish-learn-shelf]");
      if (shelf?.dataset.spanishLearnShelf !== level && !url.searchParams.has("level")) {
        url.searchParams.set("level", level);
        window.location.replace(url.href);
      } else if (shelf?.dataset.spanishLearnShelf === level && !shelf.open) {
        shelf.open = true;
        requestAnimationFrame(() => window.LingoFlowScroll?.reveal(
          shelf.querySelector(".spanish-learn-level-body"), {position: "anchor"},
        ));
      }
    } else if (url.hash === "#spanish-interactive" && !document.getElementById("spanish-interactive")) {
      url.searchParams.set("view", "exercises");
      window.location.replace(url.href);
    }
  }
  window.addEventListener("hashchange", revealSection);
  revealSection();
})();
