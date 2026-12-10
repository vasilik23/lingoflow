# Test-only third course

The runtime registry does not register courses by default. The integration
suite loads a fixture containing a v1 catalogue and the choice content for its
two A1 activities, then registers it temporarily. The production selector and
API do not expose that fixture. There is no separate secret URL or environment
variable to activate it.

The registered package uses the existing study-language preference, owner and
course scoped storage, and shared choice grader. Web Today and Learn open the
same activities which the native bootstrap offers as typed references.
`GET /api/v1/courses/{course_id}/activities/{activity_id}/` returns the question
without an answer key. A correct answer on the usual `/answer/` endpoint must
be acknowledged by the existing completion store before being reported as
saved. The existing `/continuation/` endpoint reads that state. Study course ID
and interface locale remain independent. No database migration or production
learner write is required for the exercise.

Tests check selection, the web form with CSRF, native profile and bootstrap
responses, completion across the two client surfaces, a shared Spanish
activity ID, switching back to Polish, isolation for a second owner, store
failure and replay. The storage boundary is tested through an in-memory
Supabase transport double, not against a production account.

This is a two-activity choice-lesson prototype, not an Italian course. Before
any new course is exposed to learners, extend the runtime for the desired
formats (reading, audio and drills), review progress/history/review and
privacy-export coverage, and verify on actual devices and a staging database.

Expo uses the same server contracts through Profile → study language and Today →
lesson → answer → next lesson. Its chooser only appears when the backend lists
an available package. Unsupported native sections are hidden while the prototype
course is active rather than opening Polish practice. Tests exercise the native
screen handlers and wire validation, not a physical iPhone or a distributed
build. The one-level package only validates choice lessons; it is not an Italian
launch or a claim that every Polish/Spanish exercise type has package parity.
