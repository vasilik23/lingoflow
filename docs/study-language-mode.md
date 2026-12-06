# Active study language (web)

The feature is off by default. With `STUDY_LANGUAGE_SWITCH_ENABLED=true`
learners choose a study language on registration and can change it from the
profile menu. The old direct Languages URL redirects to that selector.
Interface locale remains separate. Current accounts without a preference
continue in Polish, including when a previously chosen pilot is disabled.

The preference is saved as `lingoflow_study_language` in Supabase Auth user
metadata at signup or through the current user's own authenticated update.
It is an editable UX preference, not an authorization claim or RLS input.
No migration, learning-data rewrite, or global language cookie is used.

Spanish shows the existing café pilot and its browser-local repeat card,
not a translated copy of the Polish catalogue. Today, Learn, and Practice
switch with the active course; stale browser paths to Polish content lead back
to Learn. Native API contracts and Polish lesson IDs are unchanged. Polish
content is restored when the learner switches back.

Preview: configure the two flags below on the feature branch only. Production
is unchanged until the first flag is explicitly enabled there:

- `STUDY_LANGUAGE_SWITCH_ENABLED=true`
- `SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=true` (to make Spanish selectable).

To disable the selector and keep the original Polish web navigation, turn off
the language-switch flag and redeploy. The saved preference is not deleted.

### Spanish review spacing

Existing due dates remain unchanged. The first review is still scheduled for
the day after saving. On a due card, opening the answer reveals two ratings:
a difficult recall schedules tomorrow; successful recalls use 3, 7 and 14-day
intervals, capped at 14 days. The interval is based on the prior scheduled
interval, not elapsed time if a learner arrives late.

Roll out the backwards-compatible `20261206101905_spanish_review_spacing.sql`
migration before enabling `SPANISH_SPACED_REVIEW_ENABLED=true`. No backfill is
needed. The old one-day `review` RPC continues to work, so turning off the flag
restores the previous UI without changing currently scheduled dates. Test with
`supabase/tests/study_lesson_state.sql` and `supabase/tests/spanish_review_spacing.sql`
on a disposable database before enabling in production.
