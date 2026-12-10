# Course-scoped dialogue

Expo uses the same reply controls and
`/api/v1/courses/{course_id}/activities/{activity_id}/dialogue/` contract for
Polish choice scenarios and Spanish branching roleplays. A GET returns the
opening turn. A POST sends the choices from the start, and the server
validates each edge and returns only the next line, available replies, or
an ending. An unavailable server leaves the last acknowledged turn intact.

Polish keeps the current feedback and does not write progress. Spanish
confirms success only after the learner's existing course-scoped roleplay
completion is saved. Polish sequence/free-response tasks, web dialogues,
and the legacy mobile endpoints keep their existing behavior.
