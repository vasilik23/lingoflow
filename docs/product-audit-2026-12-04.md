# Product & UX Audit — 2026-12-04

## Scope & Environment

- **Date:** 2026-12-04
- **Commit:** `294473a6ac29aa991d40c10b60a774dfd27de3cd` (`main`, after multicourse UI & Polish/Spanish UX fixes `#484`–`#494`)
- **Environments audited:**
  1. **Public Production (read-only):** `https://lingoflow-learn.vercel.app` via real headless Chromium (`chromium-1208` / Google Chrome for Testing), desktop `1280×800` and mobile `390×844` (2x DPR), RU/PL/EN.
  2. **Isolated local Django fixture:** temporary copy of `backend/db.sqlite3` with `STUDY_LANGUAGE_SWITCH_ENABLED=true`, `SPANISH_CAFE_PILOT_ENABLED=true`, `SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=true`, and in-memory stubbed `authenticate_access_token` / `update_study_language` (no writes to Production or Supabase).
- **Mocks / boundaries:** Local authenticated flows used a synthetic test user (`audit-local@example.com`) and local SQLite; no real Supabase account creation, no live AI provider calls, and no real TTS audio quality evaluation.

## Passed Flows

- **Public Production Chromium (18 viewport/route checks):** `/`, `/start/`, `/demo/`, `/demo/es/`, `/login/`, `/register/`, `/privacy/`, `/sources/`, `/offline/` at `1280×800` and `390×844` — `0` horizontal overflows, `0` console errors, `0` failed network requests (`>=400`), `0` unlabeled visible buttons/links, `0` missing `<h1>`.
- **Authenticated Polish & Spanish route matrix (67 GET checks across RU/PL/EN):**
  - Polish surfaces (`/`, `/tasks/`, `/learn/`, `/course/`, `/practice/`, `/reading/`, `/dictionary/`, `/dictionary/practice/`, `/mistakes/`, `/mistakes/practice/`, `/exam/b1/`, `/exam/b1/run/`, `/exam/b1/mock/`, `/writing/`, `/writing/exam/b1/`, `/listening/`, `/interaction/`, `/search/`, `/history/`, `/saved/`, `/profile/`, `/settings/`, `/learn/languages/`, `/profile/study-language/`): all `200`, valid `<h1>`, `0` unlabeled controls.
  - Spanish surfaces (`/`, `/learn/`, `/practice/`, `/profile/`, `/pilot/es/a1/cafe/`, `/pilot/es/a1/introductions/`, `/pilot/es/a1/directions/`, `/learn/es/a2/reschedule/`, `/learn/es/a2/order-mixup/`, `/learn/es/a2/yesterday/`) and Polish-route guards in Spanish mode (`/course/`, `/reading/`, `/mistakes/`, `/exam/b1/`, `/dictionary/`): all `200`, `0` Russian/Cyrillic leaks in PL/EN locales.
- **Spanish Café writing-stage continuity (`LF-ES-CAFE-DRAFT-01` re-check):** Switching UI language (`RU → EN → RU`) while on `/pilot/es/a1/cafe/?phase=write` via `/language/` (`next={{ request.get_full_path }}`) preserved `?phase=write`, `textarea#cafe-draft`, and the exact owner-scoped `data-spanish-draft` key (`lingoflow.es.<owner>.cafe`).
- **Guest `/demo/es/` localization:** RU/PL/EN headings and copy rendered cleanly with `0` Cyrillic leaks in PL/EN.

## Unrun Coverage

- Authenticated real-Chromium visual/reflow/keyboard/dark-theme pass (local Playwright Chromium cache cleared mid-session; public Production Chromium pass completed prior).
- Physical Safari / iOS VoiceOver / real microphone / signed mobile APK & iOS Simulator runtime / real old-profile recovery.
- Live AI writing/speech evaluation (`AILIVE-27-03` tracked separately via `lingoflow-ai-evaluation`).

---

## Findings

> **Resolution (2026-12-04):** `PA-20261204-01` was resolved in PR `#500` (`completion_followup`), and `PA-20261204-02` through `PA-20261204-05` were resolved in PR `#499` (`agent/audit-fixes-20261204`) with Django and Node regression coverage.

### PA-20261204-01 — Completed Spanish lessons lack a direct "Next lesson" action

- **Priority:** P2
- **Classification:** Improvement (UX / continuation friction)
- **Affected journey:** Spanish A1/A2 lesson completion (`/pilot/es/a1/*`, `/learn/es/a2/*` → `phase=done`)
- **Reproduction & evidence:**
  1. Complete `/pilot/es/a1/cafe/` (or `/learn/es/a2/reschedule/`) and save the phrase (`action=save`).
  2. Inspect the `phase=done` screen ([spanish_cafe_pilot.html](file:///Users/komissarovvasily/Documents/lingoflow/backend/templates/spanish_cafe_pilot.html#L77-L99)).
  3. Only `←` and `К урокам` (`/learn/` or `/learn/#study-level-A2`) are offered; there is no direct CTA to open the next ordered lesson (`/pilot/es/a1/introductions/` or `/learn/es/a2/order-mixup/`), even though Spanish Today (`/`) already computes `study_state.next_lesson` and Polish lessons display a direct next-lesson CTA.
- **Impact:** Adds an unnecessary navigation hop after every non-final Spanish lesson (Nielsen heuristic: *Flexibility and efficiency of use*; breaks parity with Polish lesson completion).
- **Confidence:** High
- **Acceptance criterion:** On `phase=done` (especially after saving the phrase or when `due` is already set), if a next uncompleted Spanish lesson exists, render a primary CTA linking directly to it while keeping `К урокам` as a secondary link.

---

### PA-20261204-02 — Hardcoded answer positions across all 6 Spanish lessons

- **Priority:** P2
- **Classification:** Bug / pedagogical gap
- **Affected journey:** All Spanish A1/A2 comprehension checks (`/pilot/es/a1/*`, `/learn/es/a2/*`) and `/demo/es/`
- **Reproduction & evidence:**
  - In [spanish_pilot.py](file:///Users/komissarovvasily/Documents/lingoflow/backend/polskiflow/spanish_pilot.py#L261):
    `target = "write" if answer == ("0" if action == "start" else "1") else "retry" if action == "start" else "retry-again"`
  - Verified across all 6 lessons in [spanish_lessons.py](file:///Users/komissarovvasily/Documents/lingoflow/backend/polskiflow/spanish_lessons.py): option `0` (first radio button) is **always** correct on `start`, and option `1` (second radio button) is **always** correct on `retry`.
- **Impact:** Learners quickly recognize the fixed pattern (always pick #1 on start, #2 on retry) and can advance without reading the Spanish dialogue, reducing learning value and assessment honesty.
- **Confidence:** High
- **Acceptance criterion:** Store explicit `correct_index` per question (or vary choice order across lessons) in `Mission` so correct answers are balanced between indices `0` and `1` across lessons and stages, with tests asserting the configured correct index rather than a fixed position.

---

### PA-20261204-03 — Spanish Practice tab becomes a dead-end when reviews are scheduled for a future date

- **Priority:** P2
- **Classification:** Improvement (UX / empty-state navigation)
- **Affected journey:** Spanish mode → `/practice/` after completing a lesson and saving a phrase (due tomorrow)
- **Reproduction & evidence:**
  1. Complete `/pilot/es/a1/cafe/` and click `Сохранить эту фразу` (schedules review for tomorrow).
  2. Open `/practice/` in Spanish mode ([study_mode_home.html](file:///Users/komissarovvasily/Documents/lingoflow/backend/templates/study_mode_home.html#L44-L63)).
  3. The page renders `<p class="muted">На сегодня повторений нет. Следующие уже запланированы.</p>` and a non-interactive list of upcoming items, with **no action button** to continue the next lesson (unlike the truly empty state on lines 47–52, which renders a CTA to `study_state.next_lesson`).
- **Impact:** In the most common post-lesson state (phrases saved, none due yet today), `/practice/` gives the learner no next step inside the main content area.
- **Confidence:** High
- **Acceptance criterion:** When `due_lessons` is empty and `upcoming_lessons` is non-empty, include a clear next-action CTA to `study_state.next_lesson` (or `/learn/` if all lessons are done), and/or link upcoming items to their review/done view.

---

### PA-20261204-04 — Polish-mode learner entering a Spanish lesson has no inline path to switch to Spanish

- **Priority:** P2
- **Classification:** Improvement (multicourse continuity)
- **Affected journey:** Authenticated Polish-mode learner opening `/pilot/es/a1/cafe/` (e.g. via `/demo/es/` → `Продолжить урок` or `/login/?next=/pilot/es/a1/cafe/?phase=write`)
- **Reproduction & evidence:**
  - In [spanish_cafe_pilot.html](file:///Users/komissarovvasily/Documents/lingoflow/backend/templates/spanish_cafe_pilot.html#L8) and [L93-L97](file:///Users/komissarovvasily/Documents/lingoflow/backend/templates/spanish_cafe_pilot.html#L93-L97), when `study_mode.selected.code != "es"`, both the header back button and footer CTA only link back to `/` (`Вернуться к польскому`).
  - There is no inline option to switch the active study language to Spanish or open the Spanish lesson list, whereas Spanish-mode learners visiting Polish routes receive an explicit switch prompt (`study_mode_polish_link.html`).
- **Impact:** Existing Polish learners trying Spanish from `/demo/es/` cannot continue to the rest of the Spanish course without hunting for `/profile/study-language/`.
- **Confidence:** High
- **Acceptance criterion:** On `phase=done` (or in the lesson footer) when `study_mode.selected.code != "es"`, offer a secondary link/form to switch study language to Spanish (`/profile/study-language/` or direct POST) alongside `Вернуться к польскому`.

---

### PA-20261204-05 — Spanish writing stage permits completing the lesson with an empty draft

- **Priority:** P3
- **Classification:** Improvement (UX / learning guard)
- **Affected journey:** Spanish A1/A2 writing step (`phase=write`)
- **Reproduction & evidence:**
  - In [spanish_cafe_pilot.html](file:///Users/komissarovvasily/Documents/lingoflow/backend/templates/spanish_cafe_pilot.html#L50-L65), `textarea#cafe-draft` lives outside the `<form>` (by design so learner text stays private in `sessionStorage`). Clicking `Завершить урок` immediately submits `action=finish` and marks the lesson completed even if the textarea is empty and the comparison `<details>` was never opened.
- **Impact:** Accidental taps on mobile can mark the writing step complete without any writing practice or self-check.
- **Confidence:** Medium
- **Acceptance criterion:** Keep learner text private (never transmitted), while adding a lightweight non-blocking client-side confirmation or visual nudge when `textarea#cafe-draft` is empty on submit (or disabling accidental double-tap before any input/comparison, with an explicit skip option).
