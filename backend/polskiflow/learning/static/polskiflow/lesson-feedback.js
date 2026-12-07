/* Focus fresh feedback without relying on browser autofocus or competing scrolls. */
(() => {
  const selector = '[data-lesson-feedback], [data-scroll-feedback]';
  function focusFeedback(root, initial = false) {
    if (initial) {
      if (window.performance?.getEntriesByType?.('navigation')?.[0]?.type === 'back_forward') return;
      try {
        if (window.location.hash && document.getElementById(decodeURIComponent(window.location.hash.slice(1)))) return;
      } catch (_) { /* A malformed fragment is not a usable destination. */ }
    }
    const feedback = root.matches?.(selector) ? root : root.querySelector?.(selector);
    if (!feedback || feedback.dataset.feedbackFocused) return;
    feedback.dataset.feedbackFocused = 'true';
    if (window.LingoFlowScroll) window.LingoFlowScroll.reveal(feedback, {focus: true});
    else {
      feedback.focus({preventScroll: true});
      feedback.scrollIntoView({block: 'nearest', behavior: 'instant'});
    }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => focusFeedback(document, true));
  } else {
    focusFeedback(document, true);
  }
  document.addEventListener('htmx:afterSettle', event => focusFeedback(event.target));
})();
