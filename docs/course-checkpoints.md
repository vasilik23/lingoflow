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

A checkpoint is not a lesson completion or a vocabulary review. The old web
badge still uses the learner's browser session; Expo shows the result of the
current attempt and does not claim to save a badge to the account. This change
does not write to lesson history, streaks, or review schedules. Cross-device
checkpoint badges require a separate persistence change.
