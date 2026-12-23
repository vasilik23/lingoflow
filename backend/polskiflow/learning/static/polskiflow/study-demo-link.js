(() => {
  const selector = document.querySelector('#study-language');
  const link = document.querySelector('[data-study-demo-polish]');
  if (!selector || !link) return;
  const hint = document.querySelector('#italian-selection-scope');
  const sync = () => {
    const demos = { en: link.dataset.studyDemoEnglish, es: link.dataset.studyDemoSpanish, 'it-pilot': link.dataset.studyDemoItalian };
    link.href = demos[selector.value] || link.dataset.studyDemoPolish;
    if (hint) hint.hidden = selector.value !== 'it-pilot';
  };
  sync();
  selector.addEventListener('change', sync);
  window.addEventListener('pageshow', sync);
})();
