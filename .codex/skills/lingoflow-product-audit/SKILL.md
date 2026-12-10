---
name: lingoflow-product-audit
description: Audit LingoFlow learning journeys, UX and quality with reproducible evidence and prioritized fixes. Use for requested product reviews, not routine implementation.
---

# LingoFlow product audit

Read AGENTS.md and only README's relevant future-work rows plus their linked report. Preserve stable finding IDs; historical reports do not create a second backlog. The owner has chosen continuing agent beta alongside daily usage; do not require an organized human cohort or reopen accepted editorial work. Independent language/device acceptance remains separate where unverified.

## Observe the requested journeys

Use public Production read-only journeys and authorized QA for private flows. Otherwise use isolated local fixtures, recording mocks. An audit alone does not authorize account creation, messages, destructive actions or activation of AI/monitoring; existing session authorization still applies.

Select relevant journeys: guest/demo/login; Today → lesson → saved result; reading → dictionary → review; writing/B1 → answer/timer/review/history; settings/privacy. Cover actual completion, continuation, refresh and persistence rather than page visits alone. Exercise offline, save failure, slow requests and expiry only in authorized isolated fixtures.

For shared learning journeys, cover both PL and ES and check that switching courses preserves distinct progress and expected return links. Use representative RU/PL/EN interface locales, mobile and desktop widths, keyboard and console. Check themes when affected. Synthetic text/audio only. Desktop Chromium and emulated widths do not prove physical Safari, VoiceOver, microphone, signed mobile install or real old-profile recovery.

## Assess and reproduce

- Product: next action, learning value, result clarity, honest progress/assessment claims, availability of AI/audio and recovery.
- Design: hierarchy, duplicate controls, status feedback, reflow, visible focus, labels, dialogs and obscured content. Distinguish observed task friction from taste.
- QA: exact reproduction, expected/actual behavior and cause in relevant code; ownership, stale responses, duplicate writes and failed saves where applicable. Fixture/Auth failures are not automatically Production bugs.

Use authoritative references for normative claims: [WCAG 2.2](https://www.w3.org/TR/WCAG22/) for applicable accessibility criteria and [Nielsen heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) for usability. A spot check does not establish certification. AI/schema success does not establish linguistic quality; use $lingoflow-ai-evaluation for that review.

## Report actionable evidence

Write or append a scoped docs/product-audit-YYYY-MM-DD.md. Record date, exact commit/environment, browser, widths, locales, mocks, passed flows and unrun coverage. Each finding needs stable ID, priority, classification (bug/improvement/gap), affected journey, reproduction/evidence, impact, confidence and acceptance criterion. Include source/dependency only when useful. Do not force a bug quota.

P0: demonstrated data/security loss or core outage; P1: blocked learning/assessment; P2: substantial usability/accessibility friction; P3: polish. Explain uncertain scope separately from severity. Reuse IDs for known issues and do not reopen fixed ones without a regression.

Keep only future agent actions in README, completed evidence in dated reports, and actual human/device actions in docs/human-checklist.md. Never publish tokens, personal payloads, browser state or sensitive screenshots. If fixes are requested, use development/testing/delivery skills and prior publication authorization; audit permission alone does not authorize every proposed change.
