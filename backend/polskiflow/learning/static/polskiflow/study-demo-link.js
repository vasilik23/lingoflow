(() => {
  const selector = document.querySelector('#study-language');
  const link = document.querySelector('[data-study-demo-polish]');
  if (!selector || !link) return;
  const sync = () => {
    const demos = { es: link.dataset.studyDemoSpanish, 'it-pilot': link.dataset.studyDemoItalian };
    link.href = demos[selector.value] || link.dataset.studyDemoPolish;
  };
  sync();
  selector.addEventListener('change', sync);
  window.addEventListener('pageshow', sync);
})();
