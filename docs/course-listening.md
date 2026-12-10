# Course-scoped listening

Expo's Practice → Listening uses the same screen and contract for Polish and
Spanish. `GET /api/v1/courses/{course_id}/listening/` accepts `active`, `pl`
or `es` and returns the resolved course. Spanish uses the level from Profile;
the Polish B1 exam entry explicitly uses Polish. Audio and transcripts use
the existing course materials. Spanish word gaps have both recordings and
reveal the transcript only when requested.

Answers use `POST /api/v1/courses/{course_id}/activities/{activity_id}/listening/answer/`
with the resolved, explicit course and a question ID and option index. Polish
uses its existing evaluator without a progress write. Spanish accepts a retry
without disclosing the answer on a miss, and confirms a correct result only
when the existing interactive completion ID is persisted. Existing web and
mobile API routes still work. No new app build is distributed by this change.
