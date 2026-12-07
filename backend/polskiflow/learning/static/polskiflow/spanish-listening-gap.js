(() => {
  function csrfToken() {
    const input = document.querySelector?.('input[name="csrfmiddlewaretoken"]');
    if (input && input.value) return input.value;
    const match = (document.cookie || '').match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function reportComplete(root) {
    const url = root.dataset.completeUrl;
    if (!url || root.dataset.completeReported === '1' || typeof fetch !== 'function') return;
    root.dataset.completeReported = '1';
    try {
      const headers = { 'X-Requested-With': 'XMLHttpRequest' };
      const token = csrfToken();
      if (token) headers['X-CSRFToken'] = token;
      Promise.resolve(fetch(url, { method: 'POST', credentials: 'same-origin', headers })).catch(() => {});
    } catch (_) {}
  }

  function wire(root) {
    const choices = [...root.querySelectorAll('input[type="radio"]')];
    const word = root.querySelector('[data-gap-word]');
    const reader = root.querySelector('[data-gap-reader]');
    const check = root.querySelector('[data-gap-check]');
    const status = root.querySelector('[data-gap-status]');
    if (!choices.length || !word || !reader || !check || !status) return;

    const choose = () => choices.find((item) => item.checked);
    const interfaceLanguage = reader.lang;

    function clearVerdict() {
      check.disabled = !choose();
      status.textContent = '';
      delete status.dataset.result;
      word.textContent = '____';
      reader.lang = interfaceLanguage;
      reader.textContent = root.dataset.gapBlank;
    }

    choices.forEach((choice) => choice.addEventListener('change', clearVerdict));
    check.addEventListener('click', () => {
      const current = choose();
      if (!current) return;
      const correct = current.value === root.dataset.gapAnswer;
      status.dataset.result = correct ? 'correct' : 'wrong';
      status.textContent = correct ? root.dataset.gapCorrect : root.dataset.gapWrong;
      if (correct) {
        const answer = current.labels[0].querySelector('span').textContent;
        word.textContent = answer;
        reader.lang = 'es';
        reader.textContent = answer;
        reportComplete(root);
      }
    });

    clearVerdict();
    root.hidden = false;
  }

  document.querySelectorAll('[data-listening-gap]').forEach(wire);
})();
