# Account lesson and review state

The non-Polish lesson state uses one row per account, study language and stable
catalogue lesson ID. The lesson keeps its approved phrase, sample answers and
audio in the catalogue. The account row stores only the first completion date,
the next review date and the last confirmed review date. The Polish planner,
dictionary and progress store are separate and unchanged.

Finishing a lesson does not save its phrase. Saving does not finish the
lesson. Repeated saves do not reset a schedule, and competing devices cannot
review the same due occurrence twice. The signed, owner-bound café cookie
may be imported on the original browser when there is no newer account
schedule. Its due date is preserved; it is not evidence that the lesson was
explicitly finished. The application must validate cookie expiry and owner
before calling the import helper. The API works with the learner token only.

## Deployment and rollback

1. Apply `supabase/migrations/20261203153006_study_lesson_state.sql` as one
   ordered, additive migration on the matching preview/test database.
2. Run `supabase/tests/study_lesson_state.sql` on that database as the database
   operator (the test creates synthetic users inside a rolled-back transaction).
   Verify the learner Data API can see its own empty state before exposing
   account sync. Do not copy the synthetic users to production.
3. Apply the same migration on production before deploying the client
   integration. The migration adds a table and an invoker RPC, and requests a
   PostgREST schema reload; it neither changes previous tables nor rewrites rows.
4. If the app rollout needs rollback, redeploy the previous app release or
   disable the rollout there. Keep the table and migration so account dates
   are not lost. Never delete the table as an ordinary rollback.

An unconfigured or unavailable store returns `None`, whereas an available
empty store returns an empty mapping. It is not safe to treat a failed
configured read as an empty account or promise it saved/synced.

For account-data export, call `load_study_rows(token, own_user_id, "es")`
(or the languages present in the active course registry) and
`study_rows_for_export(rows, "es")`. Include only those fields in the
export; `None` with the schema deployed is an upstream failure, not empty.
Deleting the Auth user cascades to its own state only.
