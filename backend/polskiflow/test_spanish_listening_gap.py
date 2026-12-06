from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import BY_ID
from polskiflow.spanish_listening_gap import EXERCISES, listening_gap_context
from polskiflow.spanish_phrase_builder import EXERCISES as BUILDERS


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishListeningGapTests(TestCase):
    def setUp(self):
        session = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("eb3a9699-6dee-4820-9071-1417c2d5a659", "learner@example.test", "es"),
        )
        session.start()
        self.addCleanup(session.stop)
        self.client.cookies[ACCESS_COOKIE] = "es"

    def test_exact_recorded_word_is_unique_and_the_correct_positions_are_varied(self):
        self.assertFalse(set(BUILDERS).intersection(EXERCISES))
        self.assertEqual({correct for _, correct in EXERCISES.values()}, {0, 1, 2})
        for lesson_id, (options, correct) in EXERCISES.items():
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                gap = listening_gap_context(lesson)
                self.assertEqual(len(set(options)), 3)
                self.assertEqual(gap["before"] + options[correct] + gap["after"], lesson.phrase)
                self.assertEqual(lesson.phrase.count(options[correct]), 1)

    def test_listening_warmup_uses_the_phrase_clips_and_has_an_optional_transcript(self):
        for lesson_id in EXERCISES:
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                url = reverse(lesson.route)
                self.assertNotContains(self.client.get(url), "data-listening-gap")
                self.assertRedirects(
                    self.client.post(url, {"action": "start", "answer": lesson.correct_answers[0]}),
                    f"{url}?phase=write",
                )
                for locale, title in (
                    ("ru", "Услышь пропущенное слово"),
                    ("pl", "Usłysz brakujące słowo"),
                    ("en", "Listen for the missing word"),
                ):
                    with self.subTest(locale=locale):
                        self.client.cookies["django_language"] = locale
                        page = self.client.get(f"{url}?phase=write")
                        self.assertContains(page, f'id="study-gap-title">{title}</h2>')
                        self.assertContains(page, f'{lesson_id}-phrase-normal.mp3')
                        self.assertContains(page, f'{lesson_id}-phrase-slow.mp3')
                        self.assertContains(page, '<details class="study-dialogue-transcript">')
                        self.assertContains(page, f'<p lang="es">{lesson.phrase}</p>', html=True)
                        self.assertContains(page, 'href="#cafe-draft"')
                        self.assertNotContains(page, "data-phrase-builder")
                self.assertRedirects(self.client.post(f"{url}?phase=write", {"action": "finish"}), f"{url}?phase=done")
                self.assertNotContains(self.client.get(f"{url}?phase=done"), "data-listening-gap")
