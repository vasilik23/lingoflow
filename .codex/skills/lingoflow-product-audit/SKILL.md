---
name: lingoflow-product-audit
description: Audit LingoFlow across all 4 courses (PL, ES, EN, IT), UX/UI, architecture, QA, DevOps, and business readiness with reproducible evidence and prioritized fixes.
---

# LingoFlow Product Audit

Read `AGENTS.md`, `README.md`, and the latest `docs/product-audit-YYYY-MM-DD.md` so known finding IDs are preserved and fixed items are not reopened without a regression.

## Audit dimensions (9 specialist lenses)
For comprehensive audits, evaluate or split work across:
1. **Architecture:** module boundaries, 4-course engine parity, Supabase HTTP/pooling/RLS, security, VPS/Docker readiness.
2. **Code Quality:** real bugs, route isolation (`StudyModeMiddleware`), JS/mobile edge cases, localization defects.
3. **Functional QA:** guest → demo (PL/ES/EN/IT) → auth → onboarding → Today → Course → Reading → Words → Practice → Progress → Saved/Search/Settings → Exam B1 → 503/offline recovery.
4. **UI/UX Design:** Honey Sand light / Warm Sand OLED dark tokens, WCAG 2.2 AA contrast (including `:hover`, `:focus-visible`, `[aria-pressed="true"]`), 44px touch targets, 320–1440px reflow, component consistency.
5. **Product Management:** retention loops (SRS, streaks, adaptive plan), content depth across PL/ES/EN/IT, activation, value proposition.
6. **Course Unification:** page-by-page parity matrix across `pl`, `es`, `en`, `it-pilot` (header pill, tabs, level filtering, progress accounting).
7. **Automation QA (SDET):** test coverage gaps (billing, locales `.po`↔`.mo`, orphaned `.cjs`, SQL/RLS CI coverage, flaky dates, CI speed).
8. **DevOps / SRE:** CI/CD security & linting, Dockerfile/gunicorn/whitenoise/redis, `/health/` & `/ready/`, backups, alerting, R2 CDN.
9. **Business Analysis:** Free vs Pro entitlement gating, Stripe/MoR checkout/webhook/portal, EU VAT & 14-day withdrawal, GDPR `/privacy/` & export, funnel/UTM attribution, AI unit economics.

## Evidence and reporting rules
- Write findings to `docs/product-audit-YYYY-MM-DD.md` with exact commit SHA, scope, priority (`P0` outage/security/data/money loss, `P1` blocked learning/major parity or UX defect, `P2` polish/tech debt), exact file paths and line numbers, reproduction/evidence, and acceptance criteria.
- Use normative standards: WCAG 2.2 AA and Nielsen usability heuristics. Distinguish code/fixture verification from physical-device Safari/VoiceOver/microphone acceptance.
- Keep only future actions in `README.md`, completed evidence in `docs/completed-work.md`, and human/owner decisions in `docs/human-checklist.md`. Never publish secrets, tokens, or learner payloads.
