# Course-scoped lesson analytics

The optional learning funnel records `lesson_complete` once the course's storage acknowledges a finish. Polish and Spanish retain their existing web and Expo coverage, including offline Polish replay. The Italian web pilot records `today_open` on its Today surface, `lesson_open` on an authorized catalogue activity and `lesson_complete` for a confirmed activity save. Italian phrase reviews and the optional topic check do not count as activity finishes. Audio playback events remain available for PL/ES.

The established RPC gets only the event, course code and stable catalogue lesson ID. Storage uses UTC receipt day (including late sync), not the supplied completion timestamp. Learner IDs, tokens, score, lesson answers and offline event IDs are not sent. The existing server opt-in remains off by default; failed optional metric writes don't fail the result.

For the Polish result API, a duplicate event does not add another observation. Spanish and direct Polish and Italian web saves observe each acknowledged finish. These totals describe observed finishes. Browser openings are deduplicated by event, course, activity, UTC day and tab. Italian uses the stable course code `it-pilot` in the existing language column. The course needs the additive Italian funnel migration and reuses the existing opt-in and service-role RPC.
