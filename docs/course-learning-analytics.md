# Course-scoped lesson analytics

The existing optional learning funnel records the same `lesson_complete` observation from a Polish or Spanish course once the course's storage acknowledges a lesson finish. The web paths, Expo paths and offline Polish replay all call the same server helper. The existing `today_open`, `lesson_open`, `audio_play` and day-two web handling are unchanged. Loading a native screen in the background is not a recorded opening. Drills, checkpoint passes, and vocabulary reviews aren't counted as full lessons.

The established RPC gets only the event, course code and stable catalogue lesson ID. Storage uses UTC receipt day (including late sync), not the supplied completion timestamp. Learner IDs, tokens, score, lesson answers and offline event IDs are not sent. The existing server opt-in remains off by default; failed optional metric writes don't fail the result.

For the Polish result API, a duplicate event does not add another observation; new attempts do. Spanish and direct Polish web saves still observe each acknowledged finish: their existing upserts do not report whether they inserted a new row. These totals therefore describe observed finishes, not distinct learners or guaranteed unique completions. No schema or runtime settings change is required beyond the already documented learning-funnel setup.
