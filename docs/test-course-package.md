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
build. These fixtures are not a launch or a claim that every Polish/Spanish
exercise type has package parity. A registered web package may declare multiple
levels in study order. Learn groups its activities by level, Today advances to the
next unfinished activity, and search/detail use the activity's actual level. The
native v1 projection remains limited to choice activities in the initial level;
later web-only activities are not advertised or counted by that API.

## Web extension: reading and short written answers

The baseline choice-only fixture above is unchanged. The separate
`isolated-third-course-web.json` test fixture adds two browser activities in the
same course order: a reading passage with a comprehension question, and a
standalone short-answer exercise. Its `web_text` object keys match catalogue
source IDs. A reading requires paragraphs in the learning language; both
formats require translated prompts and explanations, and one to eight authored
answers. The existing course rules govern typing, case and accents. Answers
are checked on the server and are not included in the form. Wrong answers and
unconfirmed saves can be retried without losing the text.

Today and Learn include the full sequence on desktop and mobile web.
The native API still returns only choices, skips both web-only activity IDs
in its completion count and continuation, and serves neither new format.
The test-only registration is still scoped to the test process. No new
production course, database migration, app build, reading audio or drills
are enabled by this step.

## Web extension: listening and phrase assembly

The mixed test fixture has two additional catalogue activities:

- `listening_gap` links to an existing lesson and uses the catalogue’s
  recorded `normal` and optional `slow` audio. Its `web_text` entry contains a
  two-part `gap`, accepted answers, and a translated retry hint. The form
  contains the gap, never the missing word or transcript before success.
- `phrase_builder` links to an existing lesson. Its `web_order` entry contains
  parts in display order, their correct zero-based permutation, and translated
  instructions and feedback. The correct order is not sent to the browser.
  Tap or press the tiles to order them; if JavaScript is unavailable, the
  same form works through labelled position selectors.

Both use the same confirmed, course-and-owner-scoped completion as the other
web activities. A retry preserves the typed answer or tile order. Native
endpoints ignore these activities. The short Italian MP3s are synthetic
test-only samples rendered locally with eSpeak NG; the slower version uses
FFmpeg pitch-preserving tempo adjustment. No new course is registered.

## Italian A1 web pilot

The isolated test fixture remains unregistered. The browser pilot loads the
124 A1 activities under the fixed `it-pilot` namespace with the existing
account-scoped completion store and export path. No migration or backfill is
required.

An eligible learner opts in through **Settings → Study language → Italian A1**, keeping the interface language. **Today** resumes the next incomplete
activity, **Learn** lists all 124, and **Practice** lists listening, phrase
assembly, and branching roleplays. **Profile → Progress** shows completed
pilot activities and dates.
Existing `/learn/italian-pilot/` links remain available on a standalone basis
and do not select Italian automatically.

The selected Italian mode is signed, bound to the current account and saved
in the current browser for up to 180 days. Switching courses or signing out
clears it; another browser can select it independently and see the same saved
pilot progress. Italian does not replace the Polish or Spanish account
preference, and it does not appear in registration or the native API.

Only authenticated learners allowed by `ITALIAN_PILOT_OPEN_TO_LEARNERS` or
the fallback `ITALIAN_PILOT_OWNER_ID` can select or open the pilot. Account
study sync and study language switching must remain enabled. Disabling access
does not erase completion receipts. Keep owner identifiers out of the repo.

This pilot is not a full A1 course. It demonstrates choice, writing, reading,
listening, phrase assembly and branching Italian dialogues. Each dialogue reuses
the shared server-side choice-history contract, allows retry on the same turn,
and saves only a confirmed success. The station topic moves from a short reading to a typed
ticket request and a three-turn ticket-office roleplay. The market topic moves
from reading a price to building a price question, writing a request to pay by
card, and buying apples in a two-turn roleplay. The directions topic moves from
reading a route to building and writing a question, then checking the turn in a
dialogue. The hotel topic covers checking in and asking about breakfast.
The doctor topic covers reading an appointment and describing a symptom
and its onset. Both lead from reading through phrase assembly and writing
to a branching dialogue. Every topic now includes listening with normal and
slow recordings. Station and market listening check the platform number and a
quantity. Introductions and My day each move through a short text with a
comprehension question, a listening gap, phrase assembly and a dialogue.
For these two topics the reading is the lesson that the three drills build on. The clothes shop links a short reading, a listening gap, a phrase builder for asking to try something on, a typed size request and a two-turn fitting-room dialogue. The learner can save the try-on phrase after correct completion.
The [Piper Paola voice](https://huggingface.co/rhasspy/piper-voices/blob/6b9cfaa/it/it_IT/paola/medium/MODEL_CARD)
reads the same Italian sentence in both versions. The normal MP3 uses the
synthesizer’s default pace. FFmpeg `atempo=0.8` creates the slower version
while preserving pitch. The MP3s are bundled with the web static assets.

Twelve finished activities offer one phrase each for recall. Save a phrase from
the activity and review it under Practice or via the due count on Today. The
existing account-scoped store schedules the first review for tomorrow and
returns successfully reviewed cards tomorrow; Italian does not use Spanish
adaptive intervals. No migration or native release is required. **Today** and **Profile → Progress** show the Italian streak from stable
activity completion dates, using the shared rest-day rule and seven-day strip.
Saving, repeating or reopening a phrase doesn't create a new completion day;
the review store retains the most recent review, not a daily history.
**Practice → A1 topic check** offers nine situations, one per topic. It grades complete attempts using the shared checkpoint
grader and links mistakes to the relevant activity. It is optional and
repeatable; it does not save scores, award badges or affect progress.
