from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.html import escape
from django.utils.translation import override

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import LESSONS, answer_feedback


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
class SpanishFeedbackTests(TestCase):
    def setUp(self):
        def user(token):
            return SupabaseUser(token, "learner@example.test", "es")

        auth = patch("polskiflow.auth.authenticate_access_token", side_effect=user)
        self.addCleanup(auth.stop)
        auth.start()
        self.owner = "00000000-0000-4000-8000-000000000001"
        self.other = "00000000-0000-4000-8000-000000000002"

    def test_guest_explanation_is_shown_only_after_a_correct_answer(self):
        url = reverse("spanish-guest-demo")
        explanation = "Con leche значит «с молоком». Café solo подадут без молока."
        self.assertNotContains(self.client.get(url), explanation)
        self.assertNotContains(self.client.post(url, {"answer": "1"}), explanation)
        self.assertContains(self.client.post(url, {"answer": "0"}), explanation)

    def test_each_lesson_explains_the_question_actually_answered(self):
        for lesson in LESSONS:
            with self.subTest(lesson=lesson.id):
                self.client.cookies["django_language"] = "ru"
                with override("ru"):
                    first = answer_feedback(lesson, "start")
                    retry = answer_feedback(lesson, "retry")
                self.assertTrue(first and retry)
                self.assertNotEqual(first, retry)
                self.client.cookies[ACCESS_COOKIE] = self.owner
                path = reverse(lesson.route)
                write = path + "?phase=write"
                correct_start = lesson.correct_answers[0]
                wrong_start = "1" if correct_start == "0" else "0"
                correct_retry = lesson.correct_answers[1]
                first_result = self.client.post(path, {"action": "start", "answer": correct_start}, follow=True)
                self.assertContains(first_result, first)
                self.assertNotContains(first_result, retry)
                wrong = self.client.post(path, {"action": "start", "answer": wrong_start}, follow=True)
                self.assertNotContains(wrong, first)
                self.assertNotContains(wrong, retry)
                retry_result = self.client.post(path + "?phase=retry", {"action": "retry", "answer": correct_retry}, follow=True)
                self.assertContains(retry_result, retry)
                self.assertNotContains(retry_result, first)
                self.assertContains(self.client.get(write), retry)
                self.client.cookies[ACCESS_COOKIE] = self.other
                direct = self.client.get(write)
                self.assertNotContains(direct, retry)
                self.assertNotContains(direct, first)
                self.assertNotContains(direct, "Верно.")
                self.assertContains(direct, 'data-spanish-draft')
                self.client.cookies[ACCESS_COOKIE] = self.owner
                self.client.post(write, {"action": "finish"})
                self.assertNotContains(self.client.get(write), retry)

    def test_feedback_matches_interface_language_even_after_a_switch(self):
        self.client.cookies[ACCESS_COOKIE] = self.owner
        lesson = LESSONS[-1]
        url = reverse(lesson.route)
        self.client.post(url, {"action": "start", "answer": lesson.correct_answers[0]})
        for language in ("ru", "pl", "en"):
            with self.subTest(language=language), override(language):
                self.client.cookies["django_language"] = language
                self.assertContains(self.client.get(url + "?phase=write"), escape(answer_feedback(lesson, "start")))
