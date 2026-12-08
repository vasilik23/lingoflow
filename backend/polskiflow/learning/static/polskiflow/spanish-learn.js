/* Translate old fragment-only links to their server-rendered sections. */
(() => {
  function revealSection() {
    const url = new URL(window.location.href);
    const level = Array.from(document.querySelectorAll("a[data-spanish-learn-level]"))
      .find(link => "#study-level-" + link.dataset.spanishLearnLevel === url.hash);
    if (level) {
      const shelf = document.querySelector("details[data-spanish-learn-shelf]");
      if (shelf?.dataset.spanishLearnShelf !== level.dataset.spanishLearnLevel) {
        url.searchParams.set("level", level.dataset.spanishLearnLevel);
        window.location.replace(url.href);
      } else if (!shelf.open) {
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
