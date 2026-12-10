# Course streaks on Today

Spanish Web/PWA and the native signed-in Today snapshot use the same streak rule and course activity adapter. A date counts once, regardless of how many recognized lessons, texts, drills or reviews occurred. A saved phrase, draft, due date, unknown activity ID or future date does not count. The current level filters recommendations, not the streak. A single missed day can be bridged at most once in a rolling seven days; the missed day is not counted as study.

Spanish uses the app's local date (Europe/Warsaw by default). The account data for Expo is scoped to the signed-in owner and Spanish course. Web also keeps recognizing dated activity in the same owner's existing signed browser state; dates not synced to the server are local to that browser. The Polish data source, existing date boundary, freeze rule and displayed totals are unchanged.

The Spanish `GET /api/v1/me/bootstrap/?course=active` response adds `progress.streak_days` and `progress.streak_freeze_used`. An older server that omits these fields is supported; Expo simply leaves the streak label out. No migration or writes to saved progress or review schedules are needed.
