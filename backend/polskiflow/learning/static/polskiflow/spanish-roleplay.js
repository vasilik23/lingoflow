(() => {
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
      if (moveFocus) currentReply.focus();
      status.textContent = node.result ? results[node.result] : '';
      if (node.result) status.dataset.result = node.result === 'success' ? 'correct' : 'wrong';
      else delete status.dataset.result;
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
