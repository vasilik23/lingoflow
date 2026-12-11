import json
from urllib.parse import urlsplit
from unittest.mock import patch
from zipfile import ZipFile

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress
from polskiflow.word_deck_data import COURSE_COLUMNS, DECKS
from polskiflow.word_listen import _AUDIO_DIR, _choices, daily_word_training
from polskiflow.word_deck_views import _gloss_column
from polskiflow.word_translation import matches_translation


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

    def test_writing_route_prefers_a_translation_and_keeps_today_context(self):
        for course, ui, target, answer in (
            ("pl", "pl", "en", "  THE water!  "),
            ("es", "ru", "ru", "  ВоДа!  "),
            ("it-pilot", "pl", "pl", "  WoDa!  "),
        ):
            with self.subTest(course=course, ui=ui):
                self.signin(course)
                self.client.cookies["django_language"] = ui
                path = reverse("word-listen", args=(course, "a1", "food"))
                link = f"{path}?from=today&mode=write"
                first = self.client.get(link)
                self.assertContains(first, 'name="translation"')
                self.assertContains(first, 'src="data:audio/mpeg;base64,')
                self.assertContains(first, f'id="word-translation" lang="{target}"')
                self.assertNotContains(first, 'name="answer"')
                self.assertContains(self.client.get(reverse("word-deck", args=(course, "a1", "food"))),
                                    f'href="{path}?mode=write"')
                right = self.client.post(link, {"translation": answer, "intent": "check"})
                self.assertTrue(right.context["correct"])
                self.assertIn("no-store", right["Cache-Control"])
                self.assertContains(right, '?card=2&amp;from=today&amp;mode=write')
                self.assertContains(self.client.get(f"{path}?card=2&from=today&mode=write"), 'name="translation"')
                done = self.client.get(f"{path}?card=11&from=today&mode=write")
                self.assertContains(done, "data-word-listen-complete")
                self.assertContains(done, "from=today&amp;mode=write")

    def test_writing_accepts_known_aliases_compares_unknown_and_checks_input(self):
        self.signin("es")
        url = reverse("word-listen", args=("es", "a2", "shopping")) + "?mode=write"
        self.assertTrue(self.client.post(url, {"translation": "Кассовый чек."}).context["correct"])
        self.assertTrue(matches_translation("счетчик электроэнергии", "электросчётчик", "ru"))
        self.assertFalse(matches_translation("lód", "łódź", "pl"))
        different = self.client.post(url, {"translation": "квитанция <b>тест</b>"})
        self.assertContains(different, "Сверь свой перевод")
        self.assertContains(different, "Перевод в колоде")
        self.assertContains(different, "квитанция &lt;b&gt;тест&lt;/b&gt;")
        self.assertNotContains(different, "Не совсем")
        for value in ("   ", "?!", "x" * 161):
            with self.subTest(value=value):
                invalid = self.client.post(url, {"translation": value})
                self.assertContains(invalid, 'aria-invalid="true"')
                self.assertNotContains(invalid, "Правильное значение")
                self.assertNotContains(invalid, "Перевод в колоде")
        self.assertContains(self.client.post(url, {"intent": "reveal"}), "Перевод в колоде")
        self.assertNotContains(self.client.get(url, {"translation": "чек"}), "Перевод в колоде")
        strict = Client(enforce_csrf_checks=True)
        strict.cookies.update(self.client.cookies)
        self.assertEqual(strict.post(url, {"translation": "чек"}).status_code, 403)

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
