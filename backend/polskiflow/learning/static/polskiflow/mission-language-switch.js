(() => {
  const languageForm = document.querySelector('.public-languages');
  if (!languageForm) return;
  const draft = document.getElementById('mission-draft');
  const revision = document.getElementById('mission-revision');
  const revisionDetails = revision.closest('details');
  const sample = document.getElementById('mission-sample');
  const error = document.getElementById('mission-draft-switch-error');
  const storageKey = 'lingoflow.meeting-mission.language-switch';
  const address = new URL(window.location.href);
  const resumedToken = address.searchParams.get('resume');
  const next = new URL(languageForm.elements.next.value, address);

  if (resumedToken) {
    try {
      const saved = JSON.parse(sessionStorage.getItem(storageKey));
      if (saved?.token === resumedToken) {
        draft.value = saved.draft;
        revision.value = saved.revision;
        revisionDetails.open = saved.revisionOpen;
        sample.open = saved.sampleOpen;
        sessionStorage.removeItem(storageKey);
      }
    } catch {
      // The writing fields still work when browser storage is unavailable.
    }
  }

  languageForm.addEventListener('submit', event => {
    const hasWriting = Boolean(draft.value || revision.value);
    if (!hasWriting && !revisionDetails.open && !sample.open) return;
    try {
      sessionStorage.setItem(storageKey, JSON.stringify({
        token: next.searchParams.get('resume'),
        draft: draft.value,
        revision: revision.value,
        revisionOpen: revisionDetails.open,
        sampleOpen: sample.open,
      }));
    } catch {
      if (hasWriting) {
        event.preventDefault();
        error.hidden = false;
      }
    }
  });
  languageForm.querySelectorAll('button[name="language"]').forEach(button => { button.disabled = false; });
})();
