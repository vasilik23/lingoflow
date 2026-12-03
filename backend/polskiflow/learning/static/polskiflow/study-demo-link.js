(() => {
  const selector = document.querySelector('#study-language');
  const link = document.querySelector('[data-study-demo-spanish]');
  if (!selector || !link) return;
  const sync = () => {
    link.href = selector.value === 'es'
      ? link.dataset.studyDemoSpanish : link.dataset.studyDemoPolish;
  };
  sync();
  selector.addEventListener('change', sync);
  window.addEventListener('pageshow', sync);
})();
