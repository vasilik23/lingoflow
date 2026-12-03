(() => {
  "use strict";

  function storage() {
    try { return window.sessionStorage; } catch (_) { return null; }
  }

  for (const draft of document.querySelectorAll("[data-spanish-draft]")) {
    const key = draft.dataset.spanishDraft;
    const session = storage();
    if (!session) continue;
    try { draft.value = session.getItem(key) || ""; } catch (_) {}
    draft.addEventListener("input", () => {
      try { session.setItem(key, draft.value); } catch (_) {}
    });
  }

  // The text is never sent. A successfully completed lesson clears this tab's draft.
  for (const marker of document.querySelectorAll("[data-clear-spanish-draft]")) {
    try { storage()?.removeItem(marker.dataset.clearSpanishDraft); } catch (_) {}
  }

  if (!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)) return;
  const speech = window.speechSynthesis;
  for (const block of document.querySelectorAll("[data-spanish-audio]")) {
    const controls = block.querySelector("[data-spanish-audio-controls]");
    const status = block.querySelector("[data-spanish-audio-status]");
    const text = [...block.querySelectorAll("[data-es-line]")].map((line) => line.textContent.trim()).join(" ");
    if (!controls || !status || !text) continue;
    controls.hidden = false;
    for (const button of controls.querySelectorAll("[data-spanish-rate]")) {
      button.addEventListener("click", () => {
        const voices = speech.getVoices();
        const voice = voices.find((candidate) => candidate.lang.toLowerCase() === "es-es")
          || voices.find((candidate) => /^es(?:-|$)/i.test(candidate.lang));
        speech.cancel();
        if (!voice) {
          status.textContent = block.dataset.unavailable;
          return;
        }
        status.textContent = "";
        const utterance = new window.SpeechSynthesisUtterance(text);
        utterance.lang = voice.lang;
        utterance.voice = voice;
        utterance.rate = Number(button.dataset.spanishRate);
        utterance.onerror = (error) => {
          if (error.error !== "interrupted" && error.error !== "canceled") {
            status.textContent = block.dataset.unavailable;
          }
        };
        speech.speak(utterance);
      });
    }
  }
  window.addEventListener("pagehide", () => speech.cancel());
})();
