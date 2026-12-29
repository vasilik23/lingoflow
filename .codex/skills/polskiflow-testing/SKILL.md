---
name: polskiflow-testing
description: Verify LingoFlow code, localization, database migrations, JS/mobile tests, and production deployments. Use for regression testing and release evidence.
---

# LingoFlow Testing

Resolve the Python interpreter (`backend/.venv/bin/python` locally). Run checks from the repository root or `backend/` as appropriate; confirm nonzero test discovery (zero tests discovered is a FAIL).

## Mandatory release baseline
Run before every PR and release (required by `AGENTS.md`, including docs-only PRs):
```bash
backend/.venv/bin/python backend/manage.py check
backend/.venv/bin/python backend/manage.py makemigrations --check --dry-run
backend/.venv/bin/python backend/manage.py test --parallel
git diff --check HEAD --
```
Or run the unified release runner when Node is available:
```bash
node ops/release-check.mjs backend/.venv/bin/python
```

## Targeted verification by change area
- **Localization (`django.po`, templates, `ui_text`):**
  - Run `compilemessages -l en -l pl`, `build_ui_catalog --language en`, `build_ui_catalog --language pl`, and `test_localization`, `test_english_localization`, `test_runtime_catalog`, `test_browser_localization_coverage`.
  - Verify `.po` ↔ `.mo` parity for **both** `pl` and `en` and check plural forms (`msgstr[0..2]` for `pl`, `msgstr[0..1]` for `en`).
- **UI / CSS / Accessibility:**
  - Run `test_theme_palette` (WCAG 2.2 AA contrast in light Honey Sand and dark Warm Sand OLED) and `test_scope2_ui_fixes`.
  - Check both themes, 320/390/768/1363px widths, `:hover`/`:focus-visible`/`[aria-pressed="true"]`, 44px touch targets, and keyboard navigation.
- **4-course parity (`pl`, `es`, `en`, `it-pilot`):**
  - Run `test_lessons`, `test_spanish_pilot`, `test_english_course`, `test_italian_pilot`, `test_package_courses`, `test_word_decks`, `test_practice_drills`, `test_unit_checkpoints`.
- **Billing / Auth / Security:**
  - Run `test_billing`, `test_auth`, `test_account_security`, `test_auth_rate_limit`, `test_auth_cache`. Test webhook events (`checkout.session.completed`, `customer.subscription.updated/deleted`, `invoice.payment_failed`), `billing_portal_view`, `request_has_pro_plan`, and 503 handling.
- **Client JS & Mobile:**
  - Run all `backend/polskiflow/test_*.cjs` with Node (including `test_pwa_audio_worker.cjs`, `test_listening_audio.cjs`, `test_spanish_reader_speech.cjs`).
  - For mobile changes run `npm run verify` in `mobile/`.
- **Supabase migrations & RLS:**
  - Verify ordered application, `revoke all ... from public, anon, authenticated`, RLS `(select auth.uid()) = user_id`, and run relevant `supabase/tests/*.sql`.
- **AI prompts/providers:** use `$lingoflow-ai-evaluation`.

## Post-merge production smoke
After the exact commit is `READY` in production, verify `https://lingoflow-learn.vercel.app/health/` returns `200` (and `/ready/` where configured), smoke the changed flow, and report passed, failed, and unrun checks honestly. Never publish tokens or learner data.
