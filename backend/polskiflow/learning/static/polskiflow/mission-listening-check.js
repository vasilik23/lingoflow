const listeningCheck = document.querySelector('[data-listening-check]');
if (listeningCheck) {
  const result = listeningCheck.querySelector('[data-listening-result]');
  const replay = listeningCheck.querySelector('[data-listening-replay]');
  const card = listeningCheck.closest('.listening-card');
  const audio = card.querySelector('audio');
  const errorMessage = card.querySelector('[data-listening-error]');
  const showPlaybackError = () => {
    errorMessage.textContent = errorMessage.dataset.listeningError;
  };
  // Source failures reach the audio element in the capture phase.
  audio.addEventListener('error', showPlaybackError, true);
  audio.addEventListener('playing', () => {
    errorMessage.textContent = '';
  });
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
    } catch (error) {
      if (error.name !== 'AbortError') showPlaybackError();
    }
  });
  listeningCheck.hidden = false;
}
