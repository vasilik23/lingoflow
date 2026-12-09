/* Lightweight Web Audio API micro-feedback (zero audio assets, optional mute via localStorage). */
(function () {
  var STORAGE_KEY = "lingoflow-sound-muted";
  var ctx = null;

  function isMuted() {
    try { return localStorage.getItem(STORAGE_KEY) === "1"; } catch (_) { return false; }
  }

  function setMuted(muted) {
    try {
      if (muted) localStorage.setItem(STORAGE_KEY, "1");
      else localStorage.removeItem(STORAGE_KEY);
    } catch (_) {}
  }

  function ensureContext() {
    if (ctx) return ctx;
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    try { ctx = new AC(); } catch (_) { return null; }
    return ctx;
  }

  function tone(ac, freq, startOffset, duration, type, gainPeak) {
    var osc = ac.createOscillator();
    var gain = ac.createGain();
    var t0 = ac.currentTime + startOffset;
    osc.type = type || "sine";
    osc.frequency.setValueAtTime(freq, t0);
    gain.gain.setValueAtTime(0.0001, t0);
    gain.gain.exponentialRampToValueAtTime(gainPeak, t0 + 0.015);
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + duration);
    osc.connect(gain);
    gain.connect(ac.destination);
    osc.start(t0);
    osc.stop(t0 + duration + 0.02);
  }

  function play(kind) {
    if (isMuted()) return;
    var ac = ensureContext();
    if (!ac) return;
    if (ac.state === "suspended") {
      try { ac.resume().catch(function () {}); } catch (_) {}
    }
    if (kind === "correct") {
      tone(ac, 523.25, 0, 0.11, "sine", 0.07);
      tone(ac, 659.25, 0.08, 0.15, "sine", 0.08);
    } else if (kind === "wrong") {
      tone(ac, 220, 0, 0.12, "triangle", 0.05);
      tone(ac, 185, 0.08, 0.14, "triangle", 0.05);
    } else if (kind === "complete") {
      tone(ac, 523.25, 0, 0.12, "sine", 0.07);
      tone(ac, 659.25, 0.09, 0.12, "sine", 0.08);
      tone(ac, 783.99, 0.18, 0.22, "sine", 0.09);
    }
  }

  window.LingoFlowSound = { play: play, isMuted: isMuted, setMuted: setMuted };

  document.addEventListener("DOMContentLoaded", function () {
    if (document.querySelector(".lesson-completion-card")) play("complete");
    else if (document.querySelector(".lesson-feedback.is-correct, .spanish-mistake-feedback.is-correct")) play("correct");
    else if (document.querySelector(".lesson-feedback.is-wrong, .spanish-mistake-feedback.is-wrong")) play("wrong");
  });
})();
