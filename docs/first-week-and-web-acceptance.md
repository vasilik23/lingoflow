# Web audit acceptance: key routes

This checklist covers the authorized web and mobile-browser product. It does not certify WCAG, provider configuration, production account data, or native release quality.

## Reproducible browser lab

Install Playwright in the same disposable Python environment as `backend/requirements.txt`. A local Chromium binary is required; optionally install an axe-core build locally and pass its `axe.min.js`. The lab starts a new loopback-only server with synthetic authenticated Polish, Spanish and Italian accounts and a temporary SQLite database. It discards inherited database/auth configuration. Browser requests outside that origin are blocked. No deployment, user account, token or personal content is needed.

```sh
python ops/web-audit-browser.py --chromium /path/to/chromium \
  --axe /path/to/axe.min.js --locale en --runs 3 --check-budget
```

- **Performance:** each sample opens a new browser context, disables service workers, opens Today, Learn or a lesson, and times readiness of one real control and a first click or selection. Compares browser-cache-cold fixture runs, not Vercel instance cold starts. These are local response and automation wall times, **not** Core Web Vitals, field INP, handset timing or production traffic.
- **Regression guards:** same-lab median control ready ≤1,000 ms and first action ≤750 ms; bytes observed at control readiness ≤550,000. Local gzip guards: shared CSS ≤40,000 bytes and English runtime catalogue ≤55,000 bytes. Don't equate these with the browser's real mobile transfer or report them as a production SLO. Investigate a repeated overage on the same host and screenshot what changed before changing the budgets.
- **Accessibility:** reading link name equals the visible Spanish title; translated title, level and time are descriptions, not extra name words. Full card still opens that single link; it has a visible keyboard outline. The optional axe lab visits 30 core layouts (Today, Learn, Practice, Profile, Settings across PL/ES/IT) at 320/390/1440 CSS px, across RU/PL/EN and dark/light. Separate reading label-in-name checks include a 200% simulated text resize at 720 px. The Help label in English is “My reports.” Contrast tokens are checked by `polskiflow.test_theme_palette`.
- **Recovery:** on a simulated offline finish tap, Spanish writing stays on the draft and says the lesson wasn't sent; reconnecting allows a normal retry. A separately blocked sample audio file displays an error while the slower-speed control remains available. The lab tests DOM behavior, not hardware audio or full offline operation. No assertion claims a queued answer was saved; server acknowledgement is still required.

## Audit baseline

One disposable run at 390 × 844, dark theme and English, three fresh contexts per cell, produced these local medians and asset sizes. The values vary by machine and are for comparing subsequent lab runs only.

| Route | Ready range across courses | First action range across courses |
|---|---:|---:|
| Today | 109–140 ms | 117–140 ms |
| Learn | 112–164 ms | 101–129 ms |
| Lesson | 105–174 ms | 23–54 ms |

Shared CSS was 210,434 bytes raw / 34,930 bytes using local gzip. The English catalogue was 168,731 / 49,140 bytes. No production speed regression is inferred from those resource sizes. They fit the local guards, so splitting the main bundle was deferred pending actual start-up measurements through an authorized preview on a representative device.

## Before calling the changes accepted in production

Check exact CI and the canonical release, then smoke the guest pages and the changed static assets. On a real iPhone with a test account, exercise VoiceOver and Voice Control with a visible Spanish title, increase text, toggle dark mode, play both audio speeds and test a Wi-Fi interruption during writing. Chromium is not evidence that these device or assistive-technology checks passed. Do not enter real response text into an acceptance fixture or enable new telemetry as part of this test.
