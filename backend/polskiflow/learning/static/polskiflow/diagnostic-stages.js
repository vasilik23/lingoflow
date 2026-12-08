(() => {
  const form = document.querySelector('[data-diagnostic-form]');
  if (!form) return;
  const switcher = form.querySelector('[data-diagnostic-switch]');
  const next = form.querySelector('[data-diagnostic-next]');
  const buttons = Array.from(switcher.querySelectorAll('[data-diagnostic-go]'));
  const panels = Array.from(form.querySelectorAll('[data-diagnostic-stage]'));
  const firstPanel = panels[0];
  const checks = panels[1];
  function show(stage, focus = false) {
    for (const panel of panels) panel.hidden = panel.dataset.diagnosticStage !== stage;
    for (const button of buttons) {
      if (button.dataset.diagnosticGo === stage) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    }
    if (!focus) return;
    const heading = panels.find(panel => panel.dataset.diagnosticStage === stage)
      .querySelector('[data-diagnostic-heading]');
    if (window.LingoFlowScroll) window.LingoFlowScroll.reveal(heading, {focus: true, position: 'anchor'});
    else heading.focus();
  }
  switcher.hidden = false;
  next.hidden = false;
  // A server-side error keeps all values in the form. Open the part that needs attention.
  const postedWithError = form.querySelector('[role="alert"]');
  const firstInvalid = postedWithError && form.querySelector('select:invalid, input:invalid');
  const firstIncomplete = firstInvalid?.closest('[data-diagnostic-stage]');
  show(firstIncomplete?.dataset.diagnosticStage || firstPanel.dataset.diagnosticStage);
  for (const button of buttons) button.addEventListener('click', () => show(button.dataset.diagnosticGo, true));
  next.addEventListener('click', () => {
    const incomplete = firstPanel.querySelector('select:invalid');
    if (incomplete) {
      incomplete.reportValidity();
      return;
    }
    show(checks.dataset.diagnosticStage, true);
  });
  // Submit still uses native validation and includes both parts, even when one is out of view.
  let revealing = false;
  form.addEventListener('invalid', event => {
    if (revealing) return;
    const panel = event.target.closest('[data-diagnostic-stage]');
    if (!panel) return;
    revealing = true;
    show(panel.dataset.diagnosticStage);
    window.setTimeout(() => { revealing = false; }, 0);
  }, true);
})();
