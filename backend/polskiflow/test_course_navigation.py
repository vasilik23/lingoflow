from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.content import reading_text
from polskiflow.course_navigation import ReadingOrigin, reading_query
from polskiflow.domain.topic_journeys import PILOTS
from polskiflow.spanish_reading import BY_ID


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class CourseNavigationTests(TestCase):
    def setUp(self):
        mocked = patch("polskiflow.auth.authenticate_access_token")
        self.authenticate = mocked.start()
        self.addCleanup(mocked.stop)
        self.client.cookies[ACCESS_COOKIE] = "test"

    def test_polish_topic_returns_after_opening_and_saving_a_word(self):
        self.authenticate.return_value = SupabaseUser("owner", "learner@example.test", "pl")
        topic = "housing-services"
        reading_id = PILOTS[topic]["reading_id"]
        topic_path = reverse("topic-journey", args=[topic])
        topic_page = self.client.get(topic_path)
        reader_path = topic_page.context["steps"][3]["href"]
        self.assertIn("origin=topic&origin_id=housing-services", reader_path)
        reader = self.client.get(reader_path)
        self.assertContains(reader, f'href="{topic_path}" aria-label="К теме"')
        self.assertEqual(reader.context["reader_return_href"], reader_path)

        from polskiflow.reading_views import _glossary_entries

        surface, item = next(iter(_glossary_entries(reading_text(reading_id).glossary).items()))
        url = reverse("add-dictionary-word", args=[reading_id]) + reader.context["reader_context"]
        with patch("polskiflow.reading_views.save_personal_word", return_value=True):
            returned = self.client.post(url, {"word": surface, "translation": item["translation"]}, follow=True)
        self.assertContains(returned, f'href="{topic_path}" aria-label="К теме"')
        self.assertEqual(returned.context["reader_return_href"], reader_path)

    def test_spanish_drill_origin_survives_quiz_retry_and_vocab_save(self):
        self.authenticate.return_value = SupabaseUser("owner", "learner@example.test", "es")
        reading_id = "a1-en-el-cafe"
        origin = ReadingOrigin("drill", "cafe", "phrase_builder")
        suffix = reading_query(level="A1", origin=origin)
        path = reverse("spanish-reading-detail", args=[reading_id]) + suffix
        back = reverse("spanish-interactive-practice", args=["cafe"]) + "?from=lesson"
        summary = reverse("spanish-cafe-pilot") + "?phase=done"
        reader = self.client.get(path)
        self.assertContains(reader, f'href="{back}" aria-label="К упражнению"')
        self.assertEqual(reader.context["retry_url"], path)
        answers = {f"q_{q.id}": q.correct for q in BY_ID[reading_id].questions}
        passed = self.client.post(path, answers)
        self.assertContains(passed, "data-reading-summary")
        self.assertContains(passed, f'href="{summary}" data-reading-summary')
        self.assertNotContains(passed, "data-next-reading")
        retry = self.client.get(passed.context["retry_url"] + "&attempt=retry")
        self.assertContains(retry, f'href="{back}" aria-label="К упражнению"')
        vocab_url = reverse("spanish-reading-vocab-save", args=[reading_id, 0]) + reading_query(origin=origin)
        saved = self.client.post(vocab_url, {"level": "A1", "saved": "1"}, follow=True)
        self.assertContains(saved, f'href="{back}" aria-label="К упражнению"')
        redirect = saved.redirect_chain[0][0]
        self.assertEqual(parse_qs(urlsplit(redirect).query)["origin_variant"], ["phrase_builder"])

    def test_invalid_or_unrelated_origin_uses_the_library(self):
        self.authenticate.return_value = SupabaseUser("owner", "learner@example.test", "es")
        path = reverse("spanish-reading-detail", args=["a1-en-el-cafe"])
        for origin in (
            ReadingOrigin("lesson", "introductions"),
            ReadingOrigin("drill", "cafe", "roleplay"),
            ReadingOrigin("topic", "housing-services"),
            ReadingOrigin("lesson", "https://example.test/"),
        ):
            with self.subTest(origin=origin):
                response = self.client.get(path + reading_query(level="A1", origin=origin))
                self.assertEqual(response.context["reading_back_url"], reverse("spanish-reading-library") + "?level=A1")
                self.assertEqual(response.context["retry_url"], path + "?level=A1")
                self.assertEqual(response.context["reading_summary_url"], "")
