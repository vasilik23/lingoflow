---
name: polskiflow-development
description: Implement LingoFlow Django/HTMX web features or Expo mobile changes across all 4 courses (PL, ES, EN, IT). Use for application code, UI, persistence, localization, and architecture.
---

# LingoFlow Development

## Core architecture and invariants
- Read `AGENTS.md`, the relevant row of `README.md` (single future-work queue), and affected modules before editing.
- **Web production** lives in `backend/` (Python/Django, templates, HTMX, static JS/CSS). **Mobile** lives in `mobile/` (Expo React Native, beta v1.1, currently paused — preserve `/api/v1/` contracts and `openapi_v1.py` whenever shared APIs change; read [mobile guidance](references/mobile.md) for mobile changes).
- **4 study courses:**
  - `pl` (`A1–C2`): Django ORM (`learning/models.py`, `content.py`) + Supabase stores.
  - `es` (`A1–B2`): Python catalogs (`spanish_lessons.py`, `spanish_interactive.py`, `spanish_reading.py`) + `study_lesson_state`.
  - `en` (`A1–B2`) and `it-pilot` (`A1–B2`): JSON course packages (`learning/course_packages/`) via `package_courses.py` and `package_course_views.py`. Keep new package courses registered in the shared package registry so web, search, funnel, and `/api/v1/` resolve them identically.
- **Lazy routing (`backend/polskiflow/urls.py`):** keep all routes wrapped in `_lazy(...)` to preserve fast cold starts and low memory.
- **Parallel Supabase reads:** use `parallel_reads()` (`parallel_reads.py`) for independent PostgREST calls and `supabase_urlopen()` (`supabase_http.py`) so requests share the Keep-Alive pool and `certifi` SSL context. Never call raw `urllib.request.urlopen` for Supabase/Stripe.
- **Route isolation (`study_mode.py`):** keep `StudyModeMiddleware` symmetric across `pl`, `es`, `en`, `it-pilot` and allow shared routes (such as `unit-checkpoint` for the active `language`).

## Localization and UI rules
- Keep UI locale (`ru`/`pl`/`en`), study course (`pl`/`es`/`en`/`it-pilot`), and activity identity strictly separate.
- Normalize locale codes via `(get_language() or "ru").split("-", 1)[0].lower()`.
- Whenever you add or edit user-facing Russian strings in templates or Python, update **both** `backend/locale/en/LC_MESSAGES/django.po` and `backend/locale/pl/LC_MESSAGES/django.po` with natural human translations (never raw machine translation), compile `.mo` (`manage.py compilemessages -l en -l pl`), and rebuild runtime JS catalogs (`manage.py build_ui_catalog --language en` and `--language pl`).
- Check `$lingoflow-design-system` for CSS tokens, WCAG 2.2 AA contrast, and component parity, and `$lingoflow-course-unification` for 4-course parity.
- Never return bare `HttpResponse(status=503)` or plain-text `HttpResponseBadRequest` to browser HTML forms — render a recoverable UI message with navigation back.

## Security, state, and persistence
- Model-backed or user-facing DB changes require ordered migrations in `supabase/migrations/` with explicit `revoke all ... from public, anon, authenticated;`, RLS policies using `(select auth.uid()) = user_id`, and `notify pgrst, 'reload schema';`.
- Keep local drafts, audio, and reminder state owner-scoped. Never trust raw left-most `X-Forwarded-For` for rate limits without trusted-proxy validation.
- For AI prompt/provider changes use `$lingoflow-ai-evaluation`; for billing/funnel changes use `$lingoflow-billing-analytics`.
- Always add regression tests and verify with `$polskiflow-testing` before delivering via `$polskiflow-git`.

For resuming long multi-step tasks read [working context](references/working-context.md).
