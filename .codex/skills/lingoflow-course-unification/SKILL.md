---
name: lingoflow-course-unification
description: Enforce UI, navigation, level-filtering, progress, and localization parity across all 4 LingoFlow courses (PL A1-C2, ES A1-B2, EN A1-B2, IT A1-B2).
---

# LingoFlow Course Unification

Use this skill whenever adding or modifying a page, navigation element, drill, or progress metric that spans multiple courses (`pl`, `es`, `en`, `it-pilot`). Polish (`pl`) is the reference standard for polish and clarity; `es`, `en`, and `it-pilot` must match its structure unless a feature is explicitly PL-only (e.g., B1 state exam, C1–C2 levels).

## Non-negotiable parity invariants
1. **Header & course pill (`base.html`):**
   - `toolbar-course-pill` must ALWAYS show `{CODE} · {LEVEL}` (e.g., `PL · B2`, `ES · A1`, `EN · A1`, `IT · A1`) on every authenticated learning surface (`Today`, `Course`, `Reading`, `Words`, `Practice`, `Progress`, `Search`, `Diagnostic`, `Writing`, `Listening`, `Speaking`, `Review`).
   - Every view must pass `selected_level` (or a variable resolved by `base.html`'s `{% firstof %}` chain).
2. **Active navigation tab (`learning/templatetags/ui.py`):**
   - Register every learning route in `navigation_section` so the bottom dock / desktop sidebar always highlights the active section (never empty).
   - Keep `Diagnostic`, `Reading`, `Words` (`?from=words`), and `Review` tab ownership and Back links consistent across all 4 courses.
3. **Strict level filtering:**
   - The user's active CEFR level (`PL: A1–C2`, `ES/EN/IT: A1–B2`) comes from profile/course settings (`user_course_preferences` / `profile`).
   - `Course`, `Reading`, and `Practice` must show **only** the selected level by default (never dump all A1–B2 levels together unless explicitly opened via `?topic=`).
   - `Search` (`/search/`) should support level filters across all 4 courses, ranking the active level first.
4. **Screen structure parity (5 tabs):**
   - **Today (`/`):** unified `.study-overview.study-today` container, `.today-focus-card` with selected-level progress, dynamic CTA («Начать» when 0 completed, «Продолжить» when >0 completed), daily word training, and due reviews. Never show obsolete "pilot" intro cards.
   - **Course (`/learn/` / `/course/`):** single primary `Continue` CTA (`course_resume_card.html`, never duplicated inside the open active topic), numbered topic cards (`01, 02…`) without redundant single-level folder wrappers.
   - **Words (`/practice/words/`):** identical 5 training tiles across all 4 courses; verify translation column mapping for every `(course, ui_lang)` combination (`pl + pl` uses column `5`).
   - **Progress (`/history/`):** identical layout (selected-level progress + overall summary + Week / Month / Journal panels with `7 / 30 / 90 / all` period filters and `page_size=20` pagination). All `drill-*` and `word-*` completions must be counted consistently in streak, weekly, monthly, AND journal views across all 4 courses.
5. **Cross-course route isolation (`study_mode.py`):**
   - Keep `StudyModeMiddleware` symmetric for all 4 courses: block foreign course routes cleanly while allowing shared routes (`unit-checkpoint` for the active `language`, `word-decks`, `practice-pairs/shadowing/grammar/order/translate/errors`).
   - Never expose features that don't exist for a course (hide unavailable tabs/sections cleanly instead of showing dead links or English/Italian pointing to `/practice/it/review/` without clear naming).
