/* One safe viewport for anchor targets, answer feedback and focused controls. */
(() => {
  const root = document.documentElement;
  const main = document.getElementById('main-content');
  if (!main) return;
  const toolbar = document.querySelector('.app-toolbar');
  const dock = document.querySelector('.app-nav');
  const mobile = window.matchMedia('(max-width: 999px)');
  const examBar = main.querySelector('.exam-workspace-bar, .exam-writing-bar');
  const gap = 12;

  const fixed = element => element && getComputedStyle(element).position === 'fixed';
  const sticky = element => element && getComputedStyle(element).position === 'sticky';

  function visibleDockRect() {
    if (!mobile.matches || !fixed(dock)) return null;
    const rect = dock.getBoundingClientRect();
    return rect.height > 0 && rect.width > 0 ? rect : null;
  }

  function measureChrome() {
    const toolbarHeight = sticky(toolbar) ? toolbar.getBoundingClientRect().height : 0;
    root.style.setProperty('--app-toolbar-height', Math.ceil(toolbarHeight) + 'px');
    const dockRect = visibleDockRect();
    const dockHeight = dockRect ? window.innerHeight - dockRect.top : 0;
    root.style.setProperty('--app-dock-height', Math.ceil(Math.max(0, dockHeight)) + 'px');
    root.style.setProperty('--exam-sticky-height', Math.ceil(sticky(examBar) ? examBar.getBoundingClientRect().height : 0) + 'px');
  }
  measureChrome();
  if (typeof ResizeObserver === 'function') {
    const observer = new ResizeObserver(measureChrome);
    [toolbar, dock, examBar].filter(Boolean).forEach(element => observer.observe(element));
  }
  window.addEventListener('resize', measureChrome);

  function reveal(target, options = {}) {
    if (!target || !main.contains(target) || target.closest('dialog') || !target.getClientRects().length) return;
    const viewport = window.visualViewport;
    let top = Math.max(viewport?.offsetTop || 0, sticky(toolbar) ? toolbar.getBoundingClientRect().bottom : 0);
    if (sticky(examBar) && (examBar.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING) && !examBar.contains(target)) {
      const pin = Number.parseFloat(getComputedStyle(examBar).top) || 0;
      top = Math.max(top, pin + examBar.getBoundingClientRect().height);
    }
    let bottom = viewport ? viewport.offsetTop + viewport.height : window.innerHeight;
    const dockRect = visibleDockRect();
    if (dockRect) bottom = Math.min(bottom, dockRect.top);
    top += gap;
    bottom -= gap;
    if (bottom <= top + 36) return;
    if (options.focus) target.focus({preventScroll: true});
    const rect = target.getBoundingClientRect();
    let delta = 0;
    if (options.position === 'start' || rect.top < top || (rect.top >= bottom && rect.height > bottom - top)) {
      delta = rect.top - top;
    } else if (options.position === 'anchor') {
      // For a large section only its start needs to be inside the viewport.
      if (rect.top > bottom - 36) delta = rect.top - top;
    } else if (rect.bottom > bottom) {
      // Showing the end of long feedback would hide the verdict or explanation.
      delta = rect.height > bottom - top ? rect.top - top : rect.bottom - bottom;
    }
    if (Math.abs(delta) > 1) window.scrollBy({top: delta, behavior: 'instant'});
  }

  window.LingoFlowScroll = {reveal};

  function revealFocus(target) {
    requestAnimationFrame(() => {
      if (target === document.activeElement && target.matches(':focus-visible')) reveal(target);
    });
  }
  document.addEventListener('focusin', event => {
    // Don't move pointer-focused links during their clicks.
    if (main.contains(event.target) && event.target.matches(':focus-visible')) revealFocus(event.target);
  });
  // iOS can resize/pan the visual viewport after a text field has received focus.
  window.visualViewport?.addEventListener('resize', () => {
    const target = document.activeElement;
    if (target?.matches('textarea, input:not([type=radio]):not([type=checkbox]), [contenteditable=true]')) revealFocus(target);
  });

  function revealHash() {
    if (!window.location.hash) return;
    let id;
    try { id = decodeURIComponent(window.location.hash.slice(1)); } catch (_) { return; }
    requestAnimationFrame(() => reveal(document.getElementById(id), {position: 'anchor'}));
  }
  window.addEventListener('hashchange', revealHash);
  if (window.performance?.getEntriesByType?.('navigation')?.[0]?.type !== 'back_forward') {
    if (document.readyState === 'complete') revealHash();
    else window.addEventListener('load', revealHash, {once: true});
  }
})();
