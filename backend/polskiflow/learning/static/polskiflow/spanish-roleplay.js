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
    const payload = root.querySelector('script[type="application/json"]');
    const history = root.querySelector('[data-roleplay-turns]');
    const replies = root.querySelector('[data-roleplay-replies]');
    const choices = root.querySelector('[data-roleplay-choices]');
    const status = root.querySelector('[data-roleplay-status]');
    const restart = root.querySelector('[data-roleplay-restart]');
    if (!payload || !history || !replies || !choices || !status || !restart) return;

    const { nodes, results } = JSON.parse(payload.textContent);
    if (!nodes.start) return;

    function appendLine(line, isLearner) {
      const row = document.createElement('li');
      const speaker = document.createElement('strong');
      const speech = document.createElement('span');
      speaker.textContent = isLearner ? root.dataset.roleplayYou : root.dataset.roleplayPartner;
      speech.lang = 'es';
      speech.textContent = line;
      row.tabIndex = -1;
      row.dataset.speaker = isLearner ? 'you' : 'partner';
      row.append(speaker, speech);
      history.append(row);
      return row;
    }

    function show(node, moveFocus) {
      const currentReply = appendLine(node.line, false);
      choices.replaceChildren();
      replies.hidden = !node.choices.length;
      for (const choice of node.choices) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'compact-button secondary';
        button.lang = 'es';
        button.textContent = choice.label;
        button.addEventListener('click', () => {
          appendLine(choice.label, true);
          show(nodes[choice.target], true);
          restart.hidden = false;
        });
        choices.append(button);
      }
      status.textContent = node.result ? results[node.result] : '';
      if (node.result) {
        status.dataset.result = node.result === 'success' ? 'correct' : 'wrong';
        if (node.result === 'success') reportComplete(root);
      } else delete status.dataset.result;
      if (moveFocus) {
        if (globalThis.LingoFlowScroll) globalThis.LingoFlowScroll.reveal(currentReply, {focus: true});
        else currentReply.focus();
      }
    }

    restart.addEventListener('click', () => {
      history.replaceChildren();
      restart.hidden = true;
      show(nodes.start, true);
    });

    show(nodes.start, false);
    root.hidden = false;
  }

  document.querySelectorAll('[data-spanish-roleplay]').forEach(wire);
})();
