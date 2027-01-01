(() => {
  const ui = window.PolskiFlowI18n?.t || ((text, ...values) => Array.isArray(text) ? text.map((part, i) => part + (values[i] ?? '')).join('') : text);
  let active = null;
  const players = [];
  const unavailable = () => ui('Не удалось воспроизвести аудио. Попробуй ещё раз.');
  const stopSpeech = () => {
    try {
      window.PolskiFlowAudioSession?.stopSpeech?.();
      window.speechSynthesis?.cancel?.();
    } catch (_) {}
  };
  const cancel = message => {
    stopSpeech();
    if (!active) return;
    const attempt = active;
    active = null;
    clearTimeout(attempt.timer);
    attempt.audio.onplaying = attempt.audio.onended = attempt.audio.onerror = null;
    attempt.audio.pause();
    attempt.audio.removeAttribute('src');
    attempt.audio.load();
    attempt.audio.remove();
    attempt.status.textContent = message;
    attempt.stop.disabled = true;
  };
  const levels = Array.from(document.querySelectorAll?.('[data-listening-level]') || []);
  if (levels.length) {
    const selected = document.querySelector('[data-listening-active]');
    const check = document.querySelector('[data-listening-check]');
    const sync = () => {
      const opened = levels.find(section => !section.hidden);
      levels.forEach(section => {
        section.querySelectorAll('input[type="radio"]').forEach(input => { input.disabled = section.hidden; });
        if (section.hidden) {
          if (active && section.contains(active.audio)) cancel(ui('Воспроизведение остановлено'));
          stopSpeech();
          section.querySelectorAll('audio').forEach(audio => audio.pause());
        }
      });
      check.disabled = !opened;
      if (opened) selected.value = opened.id;
      document.querySelectorAll('.listening-format-link a').forEach(link => {
        if (opened && link.getAttribute('href') === '#' + opened.id) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      });
      const activeSwitchId = opened && opened.id === 'listening-words' ? 'a1-a2-listening' : opened?.id;
      document.querySelectorAll('[data-listening-switch]').forEach(link => {
        const isCurrent = Boolean(activeSwitchId && link.dataset.listeningSwitch === activeSwitchId);
        link.classList.toggle('secondary', !isCurrent);
        if (isCurrent) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      });
    };
    const initial = levels.find(section => section.id === selected.value) || levels[0];
    levels.forEach(section => { section.hidden = section !== initial; });
    const openLinked = () => {
      const target = levels.find(section => '#' + section.id === window.location.hash);
      levels.forEach(section => { section.hidden = section !== (target || initial); });
      sync();
      if (target) requestAnimationFrame(() => window.LingoFlowScroll?.reveal(target, {position: 'anchor'}));
    };
    selected.form.classList.add('listening-enhanced');
    document.querySelectorAll('.listening-format-link a, [data-listening-switch]').forEach(link => {
      link.addEventListener('click', () => {
        const targetId = link.dataset.listeningSwitch || (link.hash ? link.hash.slice(1) : '');
        const target = levels.find(section => section.id === targetId);
        if (!target) return;
        levels.forEach(section => { section.hidden = section !== target; });
        sync();
        const chooser = link.closest?.(".listening-other-levels");
        if (chooser) {
          chooser.open = false;
          target.focus?.({preventScroll: true});
        }
      });
    });
    openLinked();
    window.addEventListener('hashchange', openLinked);
  }
  for (const name of ['dialogue', 'b1', 'b2']) {
    const player = document.querySelector('[data-' + name + '-player]');
    if (!player) continue;
    const status = player.querySelector('[data-' + name + '-status]');
    const clips = JSON.parse(document.getElementById(player.dataset.mediaId).textContent);
    player.hidden = false;
    if (!clips.full) {
      status.textContent = unavailable();
      player.querySelectorAll('button, select').forEach(control => { control.disabled = true; });
      continue;
    }
    const repeat = player.querySelector('[data-' + name + '-repeat]');
    const stop = player.querySelector('[data-listening-stop]');
    const rate = player.querySelector('[data-' + name + '-rate]');
    let lastPart = 'full';
    players.push({status, stop});
    const play = (part, label) => {
      cancel(ui('Воспроизведение остановлено'));
      lastPart = part;
      const audio = document.createElement('audio');
      audio.hidden = true;
      audio.setAttribute('data-practice-audio', '');
      audio.src = clips[part];
      audio.playbackRate = Number(rate.value);
      player.append(audio);
      const attempt = {audio, status, stop, timer: null};
      active = attempt;
      status.textContent = ui('Аудио загружается…');
      repeat.disabled = false;
      stop.disabled = false;
      audio.onplaying = () => {
        if (active !== attempt) return;
        clearTimeout(attempt.timer);
        status.textContent = name === 'dialogue' ? ui('Воспроизведение: ') + label : ui('Воспроизведение записи ' + name.toUpperCase());
      };
      audio.onended = () => {
        if (active !== attempt) return;
        cancel(name === 'dialogue' ? ui('Прослушано: ') + label : ui('Запись ' + name.toUpperCase() + ' прослушана'));
      };
      audio.onerror = () => { if (active === attempt) cancel(unavailable()); };
      attempt.timer = setTimeout(() => { if (active === attempt) cancel(unavailable()); }, 10000);
      try {
        window.PolskiFlowAudioSession?.prepare(audio);
        audio.play()?.catch(() => { if (active === attempt) cancel(unavailable()); });
      } catch (_) { cancel(unavailable()); }
    };
    player.querySelector('[data-' + name + '-play]').addEventListener('click', () => play('full', ui('весь диалог')));
    repeat.addEventListener('click', () => play(lastPart, ui('последний фрагмент')));
    stop.addEventListener('click', () => cancel(ui('Воспроизведение остановлено')));
    player.querySelectorAll('[data-dialogue-fragment]').forEach(button => {
      button.addEventListener('click', () => {
        const index = Number(button.dataset.dialogueFragment);
        play('fragment-' + index, ui`фрагмент ${index + 1}`);
      });
    });
  }
  document.querySelectorAll('[data-speech-player]').forEach(player => {
    const linesEl = document.getElementById(player.dataset.linesId || '');
    const status = player.querySelector('[data-speech-status]');
    const playBtn = player.querySelector('[data-speech-play]');
    const stopBtn = player.querySelector('[data-speech-stop]');
    const rate = player.querySelector('[data-speech-rate]');
    if (!linesEl || !playBtn || !stopBtn) return;
    let lines = [];
    try { lines = JSON.parse(linesEl.textContent || '[]'); } catch (_) { lines = []; }
    if (!lines.length || typeof window.speechSynthesis === 'undefined' || typeof window.SpeechSynthesisUtterance === 'undefined') return;
    player.hidden = false;
    players.push({status, stop: stopBtn});
    playBtn.addEventListener('click', () => {
      cancel(ui('Воспроизведение остановлено'));
      const utterance = new window.SpeechSynthesisUtterance(lines.join(' '));
      utterance.lang = player.dataset.speechLang || 'pl-PL';
      utterance.rate = Number(rate?.value || 1);
      stopBtn.disabled = false;
      if (status) status.textContent = ui('Аудио загружается…');
      utterance.onstart = () => { if (status) status.textContent = ui('Воспроизведение: ') + ui('весь диалог'); };
      utterance.onend = () => {
        if (status) status.textContent = ui('Готово к воспроизведению');
        stopBtn.disabled = true;
      };
      utterance.onerror = () => {
        if (status) status.textContent = unavailable();
        stopBtn.disabled = true;
      };
      try {
        window.PolskiFlowAudioSession?.prepareSpeech?.(utterance);
        window.speechSynthesis.speak(utterance);
      } catch (_) {
        if (status) status.textContent = unavailable();
        stopBtn.disabled = true;
      }
    });
    stopBtn.addEventListener('click', () => {
      stopSpeech();
      if (status) status.textContent = ui('Воспроизведение остановлено');
      stopBtn.disabled = true;
    });
  });
  window.addEventListener('pagehide', () => {
    cancel(ui('Готово к воспроизведению'));
    players.forEach(({status, stop}) => { if (status) status.textContent = ui('Готово к воспроизведению'); if (stop) stop.disabled = true; });
  });
})();
