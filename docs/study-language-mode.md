# Active study language (web)
 
The feature is off by default. With `STUDY_LANGUAGE_SWITCH_ENABLED=true`
learners choose a study language on registration and can change it from the
profile menu. The existing Languages entry points to the same selector.
Interface locale remains separate. Current accounts without a preference
continue in Polish, including when a previously chosen pilot is disabled.
 
The preference is saved as `lingoflow_study_language` in Supabase Auth user
metadata at signup or through the current user's own authenticated update.
It is an editable UX preference, not an authorization claim or RLS input.
No migration, learning-data rewrite, or global language cookie is used.
 
Spanish shows the existing café pilot and its browser-local repeat card,
not a translated copy of the Polish catalogue. Today, Learn, and Practice
switch with the active course; stale browser paths to Polish content lead back
to Learn. Native API contracts and Polish lesson IDs are unchanged. Polish
content is restored when the learner switches back.
 
Preview: configure the two flags below on the feature branch only. Production
is unchanged until the first flag is explicitly enabled there:
 
- `STUDY_LANGUAGE_SWITCH_ENABLED=true`
- `SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=true` (to make Spanish selectable).
 
To disable the selector and keep the original Polish web navigation, turn off
the language-switch flag and redeploy. The saved preference is not deleted.
