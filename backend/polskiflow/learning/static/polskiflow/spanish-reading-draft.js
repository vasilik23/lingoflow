(() => {
  "use strict";

  const quiz = document.querySelector("[data-es-reading-quiz-draft]");
  if (!quiz) return;
  const key = quiz.dataset.esReadingQuizDraft;
  if (!key) return;
  let storage;
  try { storage = window.sessionStorage; } catch (_) { return; }

  const form = quiz.querySelector(".spanish-reading-form");
  if (!form) {
    // Drop the draft on a rendered result, not at submit: a failed request
    // should never erase choices. The next explicit retry is a clean attempt.
    try { storage.removeItem(key); } catch (_) {}
    return;
  }
  const radios = Array.from(form.querySelectorAll('input[type="radio"]'));
  const notice = quiz.querySelector("[data-es-reading-restored]");

  function save() {
    try {
      const answers = Object.fromEntries(radios.filter(r => r.checked).map(r => [r.name, r.value]));
      storage.setItem(key, JSON.stringify(answers));
    } catch (_) {}
  }

  function restore() {
    let saved;
    try { saved = JSON.parse(storage.getItem(key) || "{}"); } catch (_) { return; }
    if (!saved || typeof saved !== "object" || Array.isArray(saved)) return;
    const serverAnswers = new Set(radios.filter(r => r.defaultChecked).map(r => r.name));
    let restored = false;
    for (const radio of radios) {
      // A server-validated answer from a partial POST takes precedence.
      if (serverAnswers.has(radio.name)) {
        radio.checked = radio.defaultChecked;
      } else {
        radio.checked = saved[radio.name] === radio.value;
        restored ||= radio.checked;
      }
    }
    if (notice) notice.hidden = !restored;
    if (serverAnswers.size) save();
  }

  restore();
  form.addEventListener("change", event => {
    if (!radios.includes(event.target)) return;
    if (notice) notice.hidden = true;
    save();
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted) restore();
  });
})();
