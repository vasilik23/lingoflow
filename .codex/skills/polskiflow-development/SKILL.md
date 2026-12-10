---
name: polskiflow-development
description: Implement LingoFlow Django/HTMX web features or Expo mobile changes. Use for application code, UI, persistence and architecture; use product-audit for a requested review.
---

# LingoFlow development

- Read AGENTS.md, only the relevant README future row, and affected code. README is the single future-work queue; dated reports are evidence, not new queues.
- Production web lives in backend/ (Django templates/HTMX); mobile/ is a separate Expo client. Preserve both contracts when changing shared APIs. For mobile work read [mobile guidance](references/mobile.md).
- Keep domain logic in Python modules and persistence behind existing stores. Inspect whether the flow uses SQLite models or Supabase repositories before changing it. Model-backed schema changes need ordered Django and Supabase counterparts, with RLS/grants reviewed.
- For changes shared across study courses, read the [course architecture plan](../../../README.md#единая-архитектура-курсов) and [navigation contract](../../../docs/course-navigation.md). Keep UI locale, study course and activity identity separate. Reuse shared navigation and server-side activity rules. Adapt existing course catalogs and stores at their boundaries, preserve old routes and API contracts, and keep language-specific pedagogy in course data or modules.
- Preserve keyboard navigation, RU/PL/EN, themes and mobile reflow on affected UI. Check actual user journeys, not just template text.
- Local drafts/audio/reminder state must remain owner-scoped. Preserve recoverable malformed data and other owners' entries; serialize cross-tab consent/day writes under the same owner lock. Do not mark real old-profile or physical Safari acceptance from synthetic fixtures.
- For AI prompt/provider changes use $lingoflow-ai-evaluation; do not treat a runtime-success test as linguistic acceptance.
- Add meaningful regression coverage for demonstrated faults. Use $polskiflow-testing before release and $polskiflow-git for delivery. Reuse existing authorization from the session; a skill does not grant new external actions.

For efficient continuation and bounded tool output read [working context](references/working-context.md) when resuming an extended task.
