import json
from urllib.parse import urlsplit
from unittest.mock import patch
from zipfile import ZipFile

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress
from polskiflow.word_deck_data import COURSE_COLUMNS, DECKS
from polskiflow.word_listen import _AUDIO_DIR, _choices, daily_word_training
from polskiflow.word_deck_views import _gloss_column


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True,
                   SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
                   SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="test-fixture")
class WordListenTests(TestCase):
    def setUp(self):
        self.client.cookies["django_language"] = "ru"
        self.owner = "10000000-0000-4000-8000-000000000001"
        self.patcher = patch("polskiflow.auth.authenticate_access_token")
        self.authenticate = self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def signin(self, course):
        saved = course if course != "it-pilot" else "es"
        self.authenticate.return_value = SupabaseUser(self.owner, "fixture@example.test",
                                                        study_language=saved)
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        self.client.cookies.pop("web_italian_pilot", None)
        if course == "it-pilot":
            self.assertEqual(self.client.post(reverse("study-language-preferences"),
                                              {"study_language": "it-pilot"}).status_code, 302)

    def test_from_card_through_feedback_and_back_for_all_courses(self):
        for course in COURSE_COLUMNS:
            self.signin(course)
            url = reverse("word-listen", args=(course, "a1", "food"))
            self.assertContains(self.client.get(reverse("word-deck", args=(course, "a1", "food"))),
                                f'href="{url}"')
            first = self.client.get(url, {"from": "today"})
            self.assertContains(first, 'src="data:audio/mpeg;base64,')
            self.assertContains(first, 'name="answer"', count=4)
            self.assertContains(first, 'name="from" value="today"')
            self.assertNotContains(first, 'data-deck-next')
            self.assertIn("no-store", first["Cache-Control"])
            choices = first.context["choices"]
            wrong = self.client.get(url, {"answer": choices[0]["id"], "from": "today"})
            self.assertContains(wrong, "Не совсем")
            self.assertContains(wrong, "Правильное значение: <strong>вода</strong>")
            self.assertContains(wrong, '?card=2&amp;from=today')
            right = self.client.get(url, {"answer": "1"})
            self.assertContains(right, "<h3>Верно</h3>")
            self.assertEqual(self.client.get(url, {"answer": "2"}).status_code, 404)
            self.assertEqual(self.client.get(url, {"card": "-1"}).status_code, 404)
            done = self.client.get(url, {"card": "11", "from": "today"})
            self.assertContains(done, 'href="/">К плану дня')
            self.assertContains(done, "?from=today")
            self.assertNotContains(done, 'data-deck-next')

    def test_other_course_redirect_and_missing_audio_text_fallback(self):
        url = reverse("word-listen", args=("es", "a1", "food"))
        self.assertEqual(self.client.get(url).status_code, 302)
        self.signin("pl")
        self.assertRedirects(self.client.get(url), reverse("word-decks"), fetch_redirect_response=False)
        self.signin("es")
        with patch("polskiflow.word_listen._audio", return_value=""):
            page = self.client.get(url)
            self.assertContains(page, "Звук недоступен")
            self.assertContains(page, '<p lang="es">el agua</p>')
            self.assertContains(page, 'name="answer"', count=4)

    def test_today_has_one_direct_optional_entry_at_each_courses_level(self):
        fixtures = (
            ("pl", "B2", "b1", patch("polskiflow.auth_views._daily_plan", return_value=(
                DashboardProgress("Learner", "B2", 0, frozenset(), True), [], 0, 0, 15, 0,
            ))),
            ("es", "A2", "a2", patch("polskiflow.spanish_pilot.spanish_study_state",
                                     return_value={"preferred_level": "A2"})),
            ("it-pilot", "A1", "a1", patch("polskiflow.package_course_views.load_study_rows", return_value={})),
        )
        for course, preferred, level, fixture in fixtures:
            self.signin(course)
            with fixture:
                response = self.client.get(reverse("home"))
            self.assertContains(response, 'data-daily-word-training', count=1)
            url = daily_word_training(course, preferred)["url"]
            self.assertIn(f"/{course}/{level}/", url)
            self.assertContains(response, f'href="{url}"')
            self.assertContains(self.client.get(urlsplit(url).path), 'name="answer"', count=4)

    def test_all_recordings_match_inventory_and_choices_are_distinct(self):
        manifest = json.loads((_AUDIO_DIR / "manifest.json").read_text())
        for course, column in COURSE_COLUMNS.items():
            with ZipFile(_AUDIO_DIR / f"{course}.zip") as bank:
                self.assertIsNone(bank.testzip())
                expected = {}
                for level, topics in DECKS.items():
                    for topic, (_, words) in topics.items():
                        buckets = set()
                        for pos, word in enumerate(words, 1):
                            clip = f"{level}/{topic}/{pos}.mp3"
                            expected[clip] = word[column]
                            self.assertGreater(len(bank.read(clip)), 1200)
                            for locale in ("ru", "pl", "en"):
                                gloss = _gloss_column(course, locale)
                                choices = _choices(words, pos, gloss)
                                self.assertEqual(len({entry["text"] for entry in choices}), 4)
                                self.assertIn({"id": str(pos), "text": word[gloss]}, choices)
                                buckets.add(next(i for i, entry in enumerate(choices) if entry["id"] == str(pos)))
                        self.assertEqual(buckets, {0, 1, 2, 3})
                self.assertEqual(manifest["clips"][course], expected)
                self.assertCountEqual(bank.namelist(), expected)
