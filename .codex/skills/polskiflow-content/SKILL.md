---
name: polskiflow-content
description: Create, revise, and release LingoFlow learning material across all 4 courses (PL A1-C2, ES/EN/IT A1-B2), quick drills, word decks, and R2 audio assets.
---

# LingoFlow Content

Identify the target course (`pl`, `es`, `en`, `it-pilot`), CEFR level, and content surface before editing. Consult [curriculum roadmap](../../../docs/content-roadmap.md) and [source registry](../../../docs/content-sources.md); use `$polskiflow-material-research` to verify linguistic facts and reuse rights.

## Course-specific authoring paths
- **Polish (`pl`, A1–C2):**
  - Topics live in Django/Supabase (`backend/polskiflow/learning/migrations/` + `supabase/migrations/`). Use the `content_workflow` preview, resolutions, paired migration preview, and verified promotion receipt (`docs/content-workflow.md`). Never rewrite production data when delta is zero.
  - Preserve per-item `origin`/`created_for`/`verified_at` provenance metadata, reading glossary normalization, stable question IDs, and flashcard audio coverage (`domain/flashcard_audio.json`).
- **Spanish (`es`, A1–B2):**
  - Source-backed catalogs in `backend/polskiflow/spanish_lessons.py`, `spanish_interactive.py`, and `spanish_reading.py`. Preserve stable IDs, level links, RU/PL/EN support, and audio paths.
- **English (`en`, A1–B2) and Italian (`it-pilot`, A1–B2):**
  - JSON course packages in `backend/polskiflow/learning/course_packages/` (`english-a1-b2.json`, `italian-pilot-a1.json`) plus `italian_phrase_cards.py` (phrase review pools) and `unit_checkpoints.py` (unit checkpoints).
  - Avoid 1-question-only quizzes without teaching context: pair new lessons with concise explanations/examples and audio whenever possible.

## Shared drills, word decks, and audio
- **Quick drills (`grammar_drills.py`, `order_drills.py`, `translate_drills.py`, `error_drills.py`):**
  - Cover all 4 courses (`pl` A1–C2, `es`/`en`/`it-pilot` A1–B2).
  - **Mandatory randomization rule:** always shuffle answer options deterministically or per-request in views so the correct answer is never fixed at index `0`.
  - Pass topic tags through `|ui_text` and add RU/PL/EN translations in `django.po`.
- **Word decks & Pairs/Shadowing (`word_deck_data.py`, `practice_drills.py`, `word_listen.py`):**
  - Verify column mapping for every `(course, ui_lang)` pair — especially `pl + pl` (column `5`, never `0`) and `en + en`.
  - Ensure every pair in Matching Pairs has an unambiguous, linguistically verified translation (no machine-translated idioms).
- **Audio & Cloudflare R2:**
  - Verify every referenced MP3/M4A exists, is non-empty, and is synced to R2 (`AUDIO_BASE_URL`). Never leave fixture paths (`audio/fixtures/...`) in production catalogs.

Verify with `$polskiflow-testing` and release with `$polskiflow-git`.
