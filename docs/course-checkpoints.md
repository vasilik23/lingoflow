# Unit checkpoints

On the web, course checkpoints stay in Learn → Course. Expo opens the same
short quizzes from Learn → Unit checkpoint. The Polish list follows the level
shown on the current Learn screen. The Spanish list follows the account's
Spanish level (A1 if no level is set). The optional Polish B1 exam is unchanged.

Both clients use the same catalogue, question order, and choice grading. The
Bearer-only API lists available units without answer keys and validates a full
submission against the version fetched by the client. A changed question set
must be reloaded before it can be graded. Failed network requests can be retried
without clearing selected answers. Results from a closed quiz cannot replace
the next screen.

A checkpoint is not a lesson completion or a vocabulary review. Without account
synchronization, the web badge stays in the learner's browser session and Expo
shows the current attempt result without claiming to save it.

## Account badge synchronization

With account synchronization enabled, a complete pass on either client is
saved as one receipt per account, course, level and unit. Repeat passes cannot
replace the first confirmed date. The app only labels a result as saved after
an owner-scoped read confirms the receipt. An unconfirmed write preserves the
score and lets the learner retry without re-answering. If the account badge
read is unavailable, the list still shows the course units, but does not claim
that no passes exist.

A web browser's preexisting session badge remains visible in that browser.
It is not uploaded or assigned an invented completion date: the learner may
take the checkpoint again to save it to the account. No answer choices or
expected answers are stored. Synchronized receipts appear in account exports
and are deleted along with the Auth account. They do not affect lesson history,
review schedules, streaks or the optional B1 exam.

Production uses `20261210190302_checkpoint_completions.sql` and the
`CHECKPOINT_ACCOUNT_SYNC_ENABLED` flag. The flag defaults to off for other
deployments. The Supabase writer key belongs in the server environment.
Authenticated learners can read only their own rows
through RLS and have no receipt write grants. Neither web nor Expo receives the
writer key. To pause new writes while keeping existing receipts visible and in
privacy exports, remove the backend writer key but leave account sync enabled.
