"""Verification tests for full 4-course functional parity (PL, ES, EN, IT)."""

from unittest.mock import patch

from django.core import signing
from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    ENGLISH_COURSE_ENABLED=True,
    ITALIAN_PILOT_ENABLED=True,
    ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
)
class MultiCourseFunctionalParityTests(TestCase):
    def setUp(self):
        self.authenticate = patch("polskiflow.auth.authenticate_access_token")
        self.user_from_token = self.authenticate.start()
        self.addCleanup(self.authenticate.stop)

    def _sign_in(self, study_language="es", user_id="11111111-1111-4111-8111-111111111111"):
        self.client.cookies.clear()
        user = SupabaseUser(user_id, "parity@example.com", study_language)
        self.user_from_token.return_value = user
        self.client.cookies[ACCESS_COOKIE] = "fixture-token"
        return user

    def test_writing_speaking_listening_work_for_es_en_it(self):
        for course_code, expected_lang in (("es", "es"), ("en", "en"), ("it-pilot", "it")):
            self._sign_in(course_code)

            writing = self.client.get(reverse("writing-practice"))
            self.assertEqual(writing.status_code, 200, f"writing failed for {course_code}")
            self.assertContains(writing, f'lang="{expected_lang}"')

            speaking = self.client.get(reverse("interaction-practice"))
            self.assertEqual(speaking.status_code, 200, f"interaction failed for {course_code}")
            self.assertContains(speaking, f'lang="{expected_lang}"')

            listening = self.client.get(reverse("listening-practice"))
            self.assertEqual(listening.status_code, 200, f"listening failed for {course_code}")
            self.assertContains(listening, f'lang="{expected_lang}"')
            self.assertNotContains(listening, 'id="c1-listening"')

    def test_interaction_choice_post_grades_for_es_en_it(self):
        cases = (
            ("es", "es-int-a1-shop", "a"),
            ("en", "en-int-a1-coffee", "a"),
            ("it-pilot", "it-int-a1-ticket", "a"),
        )
        for course_code, scenario_id, option_id in cases:
            self._sign_in(course_code)
            response = self.client.post(
                reverse("interaction-practice"),
                {"scenario_id": scenario_id, "task_type": "choice", "option_id": option_id},
            )
            self.assertEqual(response.status_code, 200, f"interaction POST failed for {course_code}")
            self.assertContains(response, "Подходящий ответ")

    @patch("polskiflow.reading_views.load_personal_words", return_value=[])
    @patch("polskiflow.reading_views.save_personal_word", return_value=True)
    def test_personal_dictionary_unlocked_for_es_en_it(self, mock_save, _mock_load):
        for course_code in ("es", "en", "it-pilot"):
            self._sign_in(course_code)

            get_resp = self.client.get(reverse("dictionary"))
            self.assertEqual(get_resp.status_code, 200, f"dictionary GET failed for {course_code}")
            self.assertContains(get_resp, "data-dictionary-add")

            post_resp = self.client.post(
                reverse("dictionary"),
                {"word": "hola", "translation": "привет", "context": "Hola amigo"},
            )
            self.assertEqual(post_resp.status_code, 302)
            self.assertEqual(post_resp["Location"], reverse("dictionary"))
        self.assertEqual(mock_save.call_count, 3)

    def test_mistakes_routes_work_for_es_en_it(self):
        routes = (
            ("es", "spanish-mistakes"),
            ("en", "english-mistakes"),
            ("it-pilot", "italian-mistakes"),
        )
        for course_code, route_name in routes:
            self._sign_in(course_code)
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200, f"{route_name} failed for {course_code}")
            self.assertContains(response, "data-es-mistakes-empty")

    @patch("polskiflow.study_review_store.load_study_rows", return_value={})
    @patch("polskiflow.saved_views.load_lesson_bookmarks", return_value=set())
    @patch("polskiflow.saved_views.load_reading_bookmarks", return_value=set())
    @patch("polskiflow.note_views.load_lesson_notes", return_value=[])
    @patch("polskiflow.collection_views.load_collections", return_value=([], []))
    @patch("polskiflow.collection_views.load_lesson_bookmarks", return_value=set())
    @patch("polskiflow.collection_views.load_reading_bookmarks", return_value=set())
    def test_course_skills_and_saved_unlocked_for_es_en_it(self, *_mocks):
        for course_code in ("es", "en", "it-pilot"):
            self._sign_in(course_code)
            for route_name in ("course-skills", "saved-learning", "lesson-notes", "collections"):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200, f"{route_name} failed for {course_code}")

    @patch("polskiflow.lesson_views.save_lesson_note", return_value=True)
    @patch("polskiflow.saved_views.set_lesson_bookmark", return_value=True)
    def test_multicourse_lesson_bookmark_and_note_posts(self, mock_bookmark, mock_note):
        for course_code, lesson_id in (("es", "cafe"), ("en", "cafe-order"), ("it-pilot", "cafe-takeaway")):
            self._sign_in(course_code)
            bm = self.client.post(
                reverse("toggle-lesson-bookmark", args=(lesson_id,)),
                {"saved": "1", "next": "/learn/"},
            )
            self.assertEqual(bm.status_code, 302)
            note = self.client.post(
                reverse("lesson-note", args=(lesson_id,)),
                {"body": "Test rule", "next": "/learn/"},
            )
            self.assertEqual(note.status_code, 302)
        self.assertEqual(mock_bookmark.call_count, 3)
        self.assertEqual(mock_note.call_count, 3)
