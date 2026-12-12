(() => {
  "use strict";

  function storage() {
    try { return window.sessionStorage; } catch (_) { return null; }
  }

  for (const draft of document.querySelectorAll("[data-spanish-draft]")) {
    const key = draft.dataset.spanishDraft;
    const session = storage();
    const status = document.querySelector?.("[data-spanish-draft-status]");
    function show(result) {
      if (!status || status.dataset.result === result) return;
      status.dataset.result = result;
      status.textContent = result === "saved" ? status.dataset.savedLabel
        : result === "unavailable" ? status.dataset.unavailableLabel : "";
    }
    const restore = () => {
      if (!session) return;
      try {
        draft.value = session.getItem(key) || "";
        show(draft.value ? "saved" : "empty");
      } catch (_) { show("unavailable"); }
    };
    restore();
    window.addEventListener?.("pageshow", (event) => { if (event.persisted) restore(); });
    draft.addEventListener("input", () => {
      if (!session) { show("unavailable"); return; }
      try {
        session.removeItem(key + ".finish");
        session.setItem(key, draft.value);
        show(draft.value ? "saved" : "empty");
      } catch (_) { show("unavailable"); }
    });
  }

  // A plain or refreshed summary never clears a draft. Only the successful
  // finish redirect can consume the pending receipt for this tab and lesson.
  const completionReceipt = window.location?.hash.match(/^#finished-([a-f0-9]{32})$/)?.[1];
  if (completionReceipt) {
    for (const marker of document.querySelectorAll("[data-spanish-finish-draft]")) {
      const session = storage();
      const key = marker.dataset.spanishFinishDraft;
      try {
        if (session?.getItem(key + ".finish") !== completionReceipt) continue;
        session.removeItem(key + ".finish");
        session.removeItem(key);
        window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
      } catch (_) {}
    }
  }

  for (const form of document.querySelectorAll("[data-spanish-finish-form]")) {
    const draft = document.querySelector?.("[data-spanish-draft]");
    const notice = form.querySelector("[data-spanish-finish-notice]");
    const button = form.querySelector('button[type="submit"]');
    if (!draft || !notice || !button) continue;
    const initialLabel = button.textContent;
    let emptyConfirmed = false;
    const resetGuard = () => {
      if (!emptyConfirmed) return;
      emptyConfirmed = false;
      notice.hidden = true;
      notice.textContent = "";
      button.textContent = initialLabel;
    };
    draft.addEventListener("input", resetGuard);
    window.addEventListener?.("online", () => {
      if (notice.dataset.offline !== "1") return;
      delete notice.dataset.offline;
      notice.hidden = true;
      notice.textContent = "";
    });
    form.addEventListener("submit", (event) => {
      if (window.navigator?.onLine === false && form.dataset.offlineNotice) {
        event.preventDefault();
        emptyConfirmed = false;
        notice.dataset.offline = "1";
        notice.textContent = form.dataset.offlineNotice;
        notice.hidden = false;
        button.textContent = initialLabel;
        return;
      }
      delete notice.dataset.offline;
      if (draft.value.trim() === "" && !emptyConfirmed) {
        event.preventDefault();
        emptyConfirmed = true;
        notice.textContent = form.dataset.emptyNotice || "";
        notice.hidden = false;
        if (form.dataset.finishAnyway) button.textContent = form.dataset.finishAnyway;
        draft.focus?.();
        return;
      }
      const receiptField = form.querySelector('[name="finish_receipt"]');
      const session = storage();
      if (!receiptField || !session) return;
      receiptField.value = "";
      try {
        const receipt = window.crypto.randomUUID().replace(/-/g, "");
        session.setItem(draft.dataset.spanishDraft + ".finish", receipt);
        receiptField.value = receipt;
      } catch (_) {}
    });
  }

  for (const block of document.querySelectorAll("[data-spanish-audio]")) {
    const controls = block.querySelector("[data-spanish-audio-controls]");
    const status = block.querySelector("[data-spanish-audio-status]");
    const player = block.querySelector("[data-spanish-player]");
    if (!controls || !status || typeof player?.play !== "function") continue;

    const buttons = [...controls.querySelectorAll("[data-spanish-src]")];
    if (!buttons.length) continue;
    let active = null;
    let attempt = 0;
    const markPlaying = (button) => {
      for (const item of buttons) item.setAttribute("aria-pressed", String(item === button));
    };
    const stop = () => {
      attempt++;
      active = null;
      player.pause();
      markPlaying(null);
    };
    const fail = () => {
      stop();
      status.textContent = block.dataset.unavailable;
    };

    controls.hidden = false;
    player.addEventListener("playing", () => markPlaying(active));
    player.addEventListener("pause", () => { if (player.paused) markPlaying(null); });
    player.addEventListener("ended", stop);
    player.addEventListener("error", () => { if (active && player.error) fail(); });
    window.addEventListener("pagehide", stop);
    const disclosure = block.closest("details");
    disclosure?.addEventListener("toggle", () => { if (!disclosure.open) stop(); });

    for (const button of buttons) {
      button.addEventListener("click", () => {
        if (active === button && !player.paused) {
          stop();
          return;
        }
        stop();
        active = button;
        const current = attempt;
        status.textContent = "";
        player.src = button.dataset.spanishSrc;
        // Set the playback audio session and begin within the same tap,
        // before any async work, for mobile Safari and in-app browsers.
        try {
          window.PolskiFlowAudioSession?.prepare(player);
          player.play()?.catch(() => { if (current === attempt) fail(); });
        } catch (_) {
          if (current === attempt) fail();
        }
      });
    }
  }
})();
