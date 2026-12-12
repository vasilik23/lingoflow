# First-week learning milestones (audit follow-up)

This is a **read-only, operator-only report**, not an application endpoint or new analytics collector. The audit acceptance used synthetic data only. It has not been run on production and no real learner counts or retention rates have been reported.

## What it measures

- **Cohort:** first recorded account activity (`profiles.activity_tracking_started_at`), grouped into complete Monday–Sunday weeks in Europe/Warsaw. This is not a signup cohort. Accounts with no activity stamp are not represented.
- **Day 1:** an account with at least one stored learning completion on its first observed calendar day, divided by all tracked accounts in that week.
- **Day 7:** among accounts that completed on Day 1, the share with another stored completion six calendar dates later. This does not count merely opening a page. An account contributes once even if two courses or multiple devices record completions.
- Read sources are existing Polish `lesson_completions.completed_at` and Spanish/Italian `study_lesson_state.completed_on`. Vocabulary scheduling, mistake and checkpoint bookkeeping are excluded; date-only Spanish/Italian rows follow the app's Warsaw calendar. Verify production's `APP_TIME_ZONE` before using this report there.
- Eight fully matured cohort weeks at most. Cohorts below 10 are omitted; either count and its rate are blank if either side of that split has fewer than 10. Only weekly totals leave the query; there are no IDs, text, logs, emails, audio, lesson titles or URLs. Do not publish, slice by course, or compare repeated fine-grained snapshots to recover small populations.

## Limits

This is **observed lesson/activity completion**, not comprehensive practice, cohort retention, or demo conversion. Observability falls when sync is off, the learner works offline/locally, or activity types have no receipt. Repeating an already completed Spanish or Italian activity can be absent, and saved dates, retroactive changes or deletions can change the report. Record coverage and the reporting date with any later operational use. Do not infer failed retention from a missing row or suppressed value.

## Synthetic verification

The fixture runner uses a fresh in-memory PostgreSQL-compatible PGlite instance. It cannot accept database credentials or a connection URL. It checks week boundaries, maturation, duplicate receipts, cross-course practice, non-learning rows, small cohorts and input time-zone independence without starting a service.

```sh
lab=$(mktemp -d)
npm install --prefix "$lab" --no-fund --no-audit @electric-sql/pglite@0.3.15
node ops/first-week-milestones-synthetic.mjs "$lab/node_modules/@electric-sql/pglite/dist/index.js"
```

The repository query is `ops/first-week-learning-milestones.sql`. It sets a five-second statement timeout and makes no schema or data changes. If a separate authorized operator decides to run it against an approved environment, use a read-only database session with the necessary table access, only the query file, and aggregate-only output.
