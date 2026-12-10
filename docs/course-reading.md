# Course-scoped reading

The mobile continuation contract now opens `kind: reading` directly. Both
courses use `GET /api/v1/courses/{course_id}/activities/{activity_id}/reading/`
with a canonical `reading-…` activity identifier and a Bearer token. The
response echoes the course and activity identifiers. The legacy Polish reader,
bookmarks, dictionary, and comprehension lessons remain unchanged.

Spanish reading uses its original web texts, normal/slow audio and localized
glossary. A GET never sends Spanish quiz answer keys. POST accepts
`{"answers":{"question-id":0}}` with every question answered; the web and API
share grading and the pass threshold. The API acknowledges completion only
after the existing Spanish account store confirms it. Mistake-review updates
use the existing Spanish hook. Back returns to the originating tab.

This slice covers reading reached from a lesson or linked Spanish drill. It
does not add a native Spanish library tab or distribute a new app build.
