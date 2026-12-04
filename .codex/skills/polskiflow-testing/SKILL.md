---
name: polskiflow-testing
description: Verify LingoFlow code and releases with Django, ops, browser, mobile and deployment checks. Use for regression testing and release evidence, including Supabase verification when affected.
---

# LingoFlow testing

Before each Python invocation use the available python-tools skill and get_python_environment for backend/manage.py. Use the returned interpreter; never hard-code a previous machine's venv path.

From the checkout being verified, run `node ops/release-check.mjs <configured-python>`. Add `--ops` for affected ops tools. Use its one-line JSON summary and open only the relevant section of the full temporary log if a check fails.

If the runner is unavailable, run the Django commands from backend/ and run `git diff --check HEAD --` from the checkout root:

~~~text
<configured-python> manage.py test
<configured-python> manage.py check
<configured-python> manage.py makemigrations --check --dry-run
~~~

Confirm nonzero test discovery and a successful exit. Running discovery from the repository root previously found zero tests. Do not treat that as PASS. Before publication also run git diff --check; run node --test ops/*.test.mjs for affected ops tools. The full Django/system/drift release baseline remains required by AGENTS.md, including documentation releases.

Choose additional verification by actual change:
- UI: real browser, relevant mobile/desktop widths, affected RU/PL/EN states, keyboard, console and recovery path. Record mocks and environment. A screenshot is not persistence evidence.
- Progress: finish a real daily-plan lesson, revisit Today, assert retained plan/checkmark plus increased count/percentage and persisted data. /tasks/ remains a compatibility redirect.
- Database: inspect prerequisites, ordered migration, counts/behavior, ownership/RLS/grants and advisors. Do not apply content previews as migrations without the verified release workflow.
- Mobile: npm run verify in mobile/; distinguish artifact checks, simulator runtime and physical device acceptance.
- AI: use $lingoflow-ai-evaluation; HTTP 200/schema PASS does not certify grammar or scoring.

After the intended exact commit is READY in Production, run a concise changed-flow smoke and deployment-scoped error/fatal log scan. Do not repeat broad production regression or the full suite without a new risk. Report failed, passed and unrun checks accurately. Physical Safari/VoiceOver/microphone/old-profile acceptance stays separate from Chromium emulation and fixtures.

Save routine full logs outside Git; return counts, status and failures. Never publish credentials, browser storage or learner submissions.
