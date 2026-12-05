from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.study_review_store import StudyRow


SAVED = date(2026, 12, 4)
DUE = date(2026, 12, 5)
NEXT_DUE = date(2026, 12, 6)


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishPracticeNavigationTests(TestCase):
    def setUp(self):
        auth = patch("polskiflow.auth.authenticate_access_token", side_effect=lambda token: SupabaseUser(
            "00000000-0000-4000-8000-000000000001", "learner@example.test", token,
        ))
        self.addCleanup(auth.stop)
        auth.start()
        self.client.cookies[ACCESS_COOKIE] = "es"
        self.practice = reverse("practice-hub")
        self.cafe = reverse("spanish-cafe-pilot")
        self.intro = reverse("spanish-introductions-pilot")

    def save(self, *paths):
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=SAVED):
            for path in paths:
                self.client.post(path + "?phase=write", {"action": "finish"})
                self.client.post(path + "?phase=done", {"action": "save"})

    def test_from_practice_review_returns_to_updated_queue(self):
        self.save(self.cafe, self.intro)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE):
            queue = self.client.get(self.practice)
            self.assertEqual(len(queue.context["study_state"]["due_lessons"]), 2)
            review_url = queue.context["study_state"]["due_lessons"][0]["review_url"]
            self.assertEqual(review_url, self.cafe + "?phase=review")
            review = self.client.get(review_url)
            self.assertContains(review, 'href="/practice/" class="nav-link active" aria-current="true"')
            self.assertContains(review, 'aria-label="К практике"')
            self.assertContains(review, 'value="reviewed"')
            self.assertNotContains(review, "data-spanish-finish-draft")
            done = self.client.post(review_url, {"action": "reviewed"}, follow=True)
            self.assertRedirects(done, self.practice)
            self.assertEqual([x["id"] for x in done.context["study_state"]["due_lessons"]], ["introductions"])
            self.assertEqual(done.context["study_state"]["upcoming_lessons"][0]["due"], NEXT_DUE)
            last_url = done.context["study_state"]["due_lessons"][0]["review_url"]
            last = self.client.post(last_url, {"action": "reviewed"}, follow=True)
            self.assertEqual(last.context["study_state"]["due_lessons"], [])
            self.assertEqual(len(last.context["study_state"]["upcoming_lessons"]), 2)

    def test_completed_lesson_phrase_can_be_saved_from_practice_without_retake(self):
        path = self.cafe + "?phase=review"
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=SAVED):
            self.assertEqual(self.client.post(path, {"action": "save"}).status_code, 400)
            self.client.post(self.cafe + "?phase=write", {"action": "finish"})
            queue = self.client.get(self.practice)
            self.assertContains(queue, "Сохранить фразу из пройденного урока")
            self.assertEqual([x["id"] for x in queue.context["study_state"]["phrases_to_save"]], ["cafe"])
            phrase = self.client.get(path)
            self.assertContains(phrase, 'aria-label="К практике"')
            self.assertContains(phrase, 'value="save"')
            self.assertNotContains(phrase, 'name="answer"')
            self.assertNotContains(phrase, "data-spanish-finish-draft")
            saved = self.client.post(path, {"action": "save"}, follow=True)
            self.assertRedirects(saved, self.practice)
            self.assertEqual(saved.context["study_state"]["phrases_to_save"], [])
            self.assertEqual([x["id"] for x in saved.context["study_state"]["upcoming_lessons"]], ["cafe"])

    def test_upcoming_review_is_read_only_and_remains_in_practice(self):
        self.save(self.cafe)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=SAVED):
            review = self.client.get(self.cafe + "?phase=review")
            self.assertContains(review, "Фраза сохранена для повторения")
            self.assertContains(review, 'aria-label="К практике"')
            self.assertNotContains(review, "data-spanish-followup")
            self.assertNotContains(review, 'value="reviewed"')
            self.assertEqual(self.client.post(self.cafe + "?phase=review", {"action": "reviewed"}).status_code, 400)

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://example.test", SUPABASE_ANON_KEY="fixture")
    def test_account_sync_failure_keeps_review_visible_without_redirecting(self):
        path = self.cafe + "?phase=review"
        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE),
            patch("polskiflow.study_review_store.load_study_rows", return_value={"cafe": StudyRow("cafe", SAVED, DUE)}),
            patch("polskiflow.study_review_store.complete_study_review", return_value=None),
        ):
            failed = self.client.post(path, {"action": "reviewed"})
            self.assertContains(failed, 'role="alert"', status_code=503)
            self.assertContains(failed, 'value="reviewed"', status_code=503)
            self.assertContains(failed, 'aria-label="К практике"', status_code=503)

    def test_direct_lesson_result_keeps_its_original_review_flow(self):
        self.save(self.cafe)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE):
            done_url = self.cafe + "?phase=done"
            result = self.client.get(done_url)
            self.assertContains(result, 'href="/learn/" class="nav-link active" aria-current="true"')
            self.assertRedirects(self.client.post(done_url, {"action": "reviewed"}), done_url)
