(() => {
  for (const group of document.querySelectorAll('[data-package-audio]')) {
    const clips = [...group.querySelectorAll('audio')];
    for (const clip of clips) clip.addEventListener('play', () => {
      for (const other of clips) if (other !== clip) other.pause();
    });
  }

  for (const root of document.querySelectorAll('[data-package-phrase]')) {
    const fallback = root.querySelector('[data-package-order-fallback]');
    const picker = root.querySelector('[data-package-order-picker]');
    const bank = root.querySelector('[data-package-order-bank]');
    const selected = root.querySelector('[data-package-order-selected]');
    const reset = root.querySelector('[data-package-order-reset]');
    const submit = root.form?.querySelector('button[type="submit"]');
    const slots = [...fallback.querySelectorAll('select')];
    const tiles = [...bank.querySelectorAll('[data-package-part]')];
    if (!submit || !slots.length || tiles.length !== slots.length) continue;

    function select(tile) {
      selected.append(tile);
      tile.setAttribute('aria-pressed', 'true');
    }

    function release(tile) {
      const following = tiles.slice(tiles.indexOf(tile) + 1).find((next) => next.parentElement === bank);
      bank.insertBefore(tile, following || null);
      tile.setAttribute('aria-pressed', 'false');
    }

    function sync() {
      const order = Array.from(selected.children, (tile) => tile.dataset.packagePart);
      slots.forEach((slot, index) => { slot.value = order[index] ?? ''; });
      submit.disabled = order.length !== tiles.length;
      reset.disabled = !order.length;
    }

    for (const slot of slots) {
      const tile = tiles.find((item) => item.dataset.packagePart === slot.value);
      if (tile?.parentElement === bank) select(tile);
      // The form still submits these named values; the visible picker handles completeness.
      slot.required = false;
    }
    for (const tile of tiles) {
      tile.addEventListener('click', () => {
        if (tile.parentElement === bank) select(tile);
        else release(tile);
        sync();
        tile.focus();
      });
    }
    reset.addEventListener('click', () => {
      for (const tile of tiles) release(tile);
      sync();
      tiles[0].focus();
    });
    sync();
    fallback.hidden = true;
    picker.hidden = false;
  }
})();
