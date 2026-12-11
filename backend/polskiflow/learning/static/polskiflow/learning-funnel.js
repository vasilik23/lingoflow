(() => {
  const config = document.querySelector('[data-learning-funnel-url]');
  if (!config) return;
  const sent = new Set();
  const pending = new Set();

  function record(event, language, lesson) {
    const key = `lf:funnel:${new Date().toISOString().slice(0, 10)}:${event}:${language}:${lesson}`;
    if (pending.has(key) || sent.has(key)) return;
    try { if (sessionStorage.getItem(key)) return; } catch {}
    pending.add(key);
    fetch(config.dataset.learningFunnelUrl, {
      method: 'POST', credentials: 'same-origin', keepalive: true,
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': config.dataset.csrf },
      body: JSON.stringify({ event, language, lesson }),
    }).then(response => {
      if (!response.ok) return;
      sent.add(key);
      try { sessionStorage.setItem(key, '1'); } catch {}
    }).catch(() => {}).finally(() => pending.delete(key));
  }

  function inspect(root) {
    const markers = root.matches?.('[data-learning-event]') ? [root] : root.querySelectorAll('[data-learning-event]');
    for (const { dataset: marker } of markers) {
      record(marker.learningEvent, marker.learningLanguage, marker.learningLesson || '');
    }
  }

  function audioStarted() {
    const marker = document.querySelector('[data-learning-event="lesson_open"]');
    if (marker && !marker.hasAttribute('data-learning-skip-audio')) {
      record('audio_play', marker.dataset.learningLanguage, marker.dataset.learningLesson);
    }
  }

  inspect(document);
  document.addEventListener('htmx:afterSwap', event => inspect(event.target));
  document.addEventListener('playing', event => { if (event.target instanceof HTMLAudioElement) audioStarted(); }, true);
  document.addEventListener('lingoflow:audio-playing', audioStarted);
})();
