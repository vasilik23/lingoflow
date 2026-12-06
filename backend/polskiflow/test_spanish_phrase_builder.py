from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.html import escape
from unittest.mock import patch

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import BY_ID
from polskiflow.spanish_phrase_builder import EXERCISES


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishPhraseBuilderTests(TestCase):
    def setUp(self):
        session = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("eb3a9699-6dee-4820-9071-1417c2d5a659", "learner@example.test", "es"),
        )
        session.start()
        self.addCleanup(session.stop)
        self.client.cookies[ACCESS_COOKIE] = "es"

    def test_phrase_parts_form_the_existing_review_phrase_and_start_shuffled(self):
        for lesson_id, (parts, order) in EXERCISES.items():
            with self.subTest(lesson_id=lesson_id):
                self.assertEqual(" ".join(parts), BY_ID[lesson_id].phrase)
                self.assertEqual(sorted(order), list(range(len(parts))))
                self.assertNotEqual(order, tuple(range(len(parts))))

    def test_builder_only_appears_before_writing_and_can_be_skipped(self):
        for lesson_id in EXERCISES:
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                url = reverse(lesson.route)
                self.assertNotContains(self.client.get(url), "data-phrase-builder")
                self.assertRedirects(
                    self.client.post(url, {"action": "start", "answer": lesson.correct_answers[0]}),
                    f"{url}?phase=write",
                )
                for locale, title in (("ru", "Собери фразу"), ("pl", "Ułóż zdanie"), ("en", "Build the sentence")):
                    with self.subTest(locale=locale):
                        self.client.cookies["django_language"] = locale
                        page = self.client.get(f"{url}?phase=write")
                        self.assertContains(page, f'id="study-phrase-title">{title}</h2>')
                        self.assertContains(page, 'href="#cafe-draft"')
                        self.assertContains(page, escape(lesson.copy[locale][-1]))
                        self.assertContains(page, "spanish-phrase-builder.js?shell=")
                # The optional exercise does not change the existing finish or review state.
                self.assertRedirects(self.client.post(f"{url}?phase=write", {"action": "finish"}), f"{url}?phase=done")
                self.assertNotContains(self.client.get(f"{url}?phase=done"), "data-phrase-builder")

    def test_other_lessons_keep_the_same_writing_screen(self):
        lesson = BY_ID["a2-hotel-luggage"]
        url = reverse(lesson.route)
        self.client.post(url, {"action": "start", "answer": lesson.correct_answers[0]})
        page = self.client.get(f"{url}?phase=write")
        self.assertContains(page, 'id="cafe-draft"')
        self.assertNotContains(page, "data-phrase-builder")
        self.assertNotContains(page, "spanish-phrase-builder.js")
