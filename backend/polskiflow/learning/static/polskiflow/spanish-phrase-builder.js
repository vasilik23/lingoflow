(() => {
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
        part.focus();
        update();
      });
    }

    check.addEventListener('click', () => {
      if (check.disabled) return;
      const correct = [...selected.children].every((part, index) => Number(part.dataset.phrasePart) === index);
      status.dataset.result = correct ? 'correct' : 'wrong';
      status.textContent = correct ? root.dataset.phraseCorrect : root.dataset.phraseWrong;
    });

    reset.addEventListener('click', () => {
      parts.forEach(returnPart);
      parts[0].focus();
      update();
    });

    root.hidden = false;
  }

  document.querySelectorAll('[data-phrase-builder]').forEach(wire);
})();
