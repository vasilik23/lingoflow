(() => {
  function csrfToken() {
    const input = document.querySelector?.('input[name="csrfmiddlewaretoken"]');
    if (input && input.value) return input.value;
    const match = (document.cookie || '').match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  async function reportComplete(root) {
    const url = root.dataset.completeUrl;
    if (!url || root.dataset.completeReported || typeof fetch !== 'function') return;
    const token = csrfToken();
    if (!token) return;

    root.dataset.completeReported = 'pending';
    try {
      const response = await fetch(url, {
        method: 'POST',
        credentials: 'same-origin',
        keepalive: true,
        redirect: 'error',
        headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': token },
      });
      if (response.ok) {
        root.dataset.completeReported = '1';
        return;
      }
    } catch {
      // Let the learner retry by checking or replaying the exercise.
    }
    delete root.dataset.completeReported;
  }

  function wire(root) {
    const choices = root.querySelector('[data-phrase-choices]');
    const selected = root.querySelector('[data-phrase-selected]');
    const check = root.querySelector('[data-phrase-check]');
    const reset = root.querySelector('[data-phrase-reset]');
    const status = root.querySelector('[data-phrase-status]');
    const parts = choices ? [...choices.querySelectorAll('[data-phrase-part]')] : [];
    if (!parts.length || !selected || !check || !reset || !status) return;

    function update() {
      check.disabled = selected.children.length !== parts.length;
      reset.disabled = !selected.children.length;
      status.textContent = '';
      delete status.dataset.result;
    }

    function returnPart(part) {
      // Restore the authored display order without moving other buttons or duplicating IDs.
      const following = parts.slice(parts.indexOf(part) + 1).find((item) => item.parentElement === choices);
      choices.insertBefore(part, following || null);
      part.setAttribute('aria-pressed', 'false');
    }

    for (const part of parts) {
      part.addEventListener('click', () => {
        if (part.parentElement === choices) {
          selected.append(part);
          part.setAttribute('aria-pressed', 'true');
        } else returnPart(part);
        if (globalThis.LingoFlowScroll) globalThis.LingoFlowScroll.reveal(part, {focus: true});
        else part.focus();
        update();
      });
    }

    check.addEventListener('click', () => {
      if (check.disabled) return;
      const correct = [...selected.children].every((part, index) => Number(part.dataset.phrasePart) === index);
      status.dataset.result = correct ? 'correct' : 'wrong';
      status.textContent = correct ? root.dataset.phraseCorrect : root.dataset.phraseWrong;
      globalThis.LingoFlowScroll?.reveal(status);
      if (correct) reportComplete(root);
    });

    reset.addEventListener('click', () => {
      parts.forEach(returnPart);
      if (globalThis.LingoFlowScroll) globalThis.LingoFlowScroll.reveal(parts[0], {focus: true});
      else parts[0].focus();
      update();
    });

    root.hidden = false;
  }

  document.querySelectorAll('[data-phrase-builder]').forEach(wire);
})();
