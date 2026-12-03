const listeningCheck = document.querySelector('[data-listening-check]');
if (listeningCheck) {
  const result = listeningCheck.querySelector('[data-listening-result]');
  const replay = listeningCheck.querySelector('[data-listening-replay]');
  const audio = listeningCheck.closest('.listening-card').querySelector('audio');
  listeningCheck.addEventListener('click', event => {
    const choice = event.target.closest('[data-listening-choice]');
    if (choice) {
      result.textContent = listeningCheck.dataset[choice.dataset.listeningChoice];
      replay.hidden = choice.dataset.listeningChoice !== 'retry';
    }
  });
  replay.addEventListener('click', async () => {
    try {
      audio.currentTime = 0;
      await audio.play();
    } catch {
      if (document.activeElement === replay) audio.focus();
    }
  });
  listeningCheck.hidden = false;
}
