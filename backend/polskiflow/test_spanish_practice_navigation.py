from datetime import date, timedelta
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
        self.reviews = self.practice + "?view=reviews"
        self.cafe = reverse("spanish-cafe-pilot")
        self.intro = reverse("spanish-introductions-pilot")

    def save(self, *paths):
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=SAVED):
            for path in paths:
                self.client.post(path + "?phase=write", {"action": "finish"})
                self.client.post(path + "?phase=done", {"action": "save"})

    def test_due_review_gets_one_primary_action_and_other_phrases_are_disclosed(self):
        self.save(self.cafe, self.intro)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE):
            response = self.client.get(self.reviews)
        self.assertContains(response, f'href="{self.cafe}?phase=review" data-spanish-review-start', count=1)
        self.assertContains(response, f'href="{self.intro}?phase=review"', count=1)
        self.assertContains(response, '<details class="exercise-support spanish-practice-disclosure">')
        self.assertContains(response, "Остальные фразы · 1")
        self.assertNotContains(response, "Запланированные повторения")

    def test_when_only_future_reviews_exist_drills_are_one_tap_away(self):
        self.save(self.cafe)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=SAVED):
            response = self.client.get(self.practice, {"view": "reviews", "interactive_level": "B1"})
            self.assertContains(response, 'href="?view=exercises&amp;interactive_level=B1" data-spanish-practice-other')
            self.assertContains(response, 'datetime="2026-12-05"')
            self.assertContains(response, "Запланированные повторения · 1")
            self.assertContains(response, f'href="{self.cafe}?phase=review"', count=1)
            drills = self.client.get(self.practice, {"view": "exercises", "interactive_level": "B1"})
            self.assertEqual(drills.context["interactive"]["quick_start"]["level"], "B1")
            self.assertLess(drills.content.index(b"data-study-quick-exercise"), drills.content.index(b"data-interactive-progress"))
        self.assertNotContains(response, "data-spanish-review-start")

    def test_level_filter_can_override_profile_and_catalog_stays_collapsed(self):
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={"preferred_level": "A1"}):
            page = self.client.get(self.practice, {"catalog_level": "B2"})
            self.assertEqual(page.context["interactive"]["selected_level"], "B2")
            self.assertContains(page, 'data-study-quick-exercise', count=1)
            self.assertNotContains(page, '<details class="card study-interactive-group" open>')
            self.assertContains(page, 'catalog_level=all#spanish-interactive')
            all_levels = self.client.get(self.practice, {"catalog_level": "all"})
            self.assertEqual(all_levels.context["interactive"]["selected_level"], "")

    def test_from_practice_review_returns_to_updated_queue(self):
        self.save(self.cafe, self.intro)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE):
            queue = self.client.get(self.reviews)
            self.assertEqual(len(queue.context["study_state"]["due_lessons"]), 2)
            review_url = queue.context["study_state"]["due_lessons"][0]["review_url"]
            self.assertEqual(review_url, self.cafe + "?phase=review")
            review = self.client.get(review_url)
            self.assertContains(review, 'href="/practice/" class="nav-link active" aria-current="true"')
            self.assertContains(review, 'aria-label="К практике"')
            self.assertContains(review, 'href="/practice/?view=reviews"')
            self.assertContains(review, 'value="reviewed"')
            self.assertNotContains(review, "data-spanish-finish-draft")
            done = self.client.post(review_url, {"action": "reviewed"}, follow=True)
            self.assertRedirects(done, self.reviews)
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
            queue = self.client.get(self.reviews)
            self.assertContains(queue, "Сохранить фразу из пройденного урока")
            self.assertEqual([x["id"] for x in queue.context["study_state"]["phrases_to_save"]], ["cafe"])
            phrase = self.client.get(path)
            self.assertContains(phrase, 'aria-label="К практике"')
            self.assertContains(phrase, 'value="save"')
            self.assertNotContains(phrase, 'name="answer"')
            self.assertNotContains(phrase, "data-spanish-finish-draft")
            saved = self.client.post(path, {"action": "save"}, follow=True)
            self.assertRedirects(saved, self.reviews)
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

    @override_settings(SPANISH_SPACED_REVIEW_ENABLED=True)
    def test_due_review_keeps_the_ratings_under_the_answer_disclosure(self):
        self.save(self.cafe)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE):
            response = self.client.get(self.cafe + "?phase=review")
        self.assertContains(response, "spanish-review.css")
        self.assertContains(response, 'id="spanish-review-prompt"', count=1)
        self.assertContains(response, 'aria-labelledby="spanish-review-rating-label"')
        html = response.content.decode()
        disclosure = html.split('<details class="study-answer review-reveal">', 1)[1].split("</details>", 1)[0]
        self.assertIn('value="review_hard"', disclosure)
        self.assertIn('value="review_recalled"', disclosure)
        self.assertIn('aria-describedby="spanish-review-prompt"', disclosure)
        self.assertContains(response, 'aria-label="К практике"', count=1)
        self.assertNotContains(response, 'class="study-actions lesson-footer-actions"')

    @override_settings(SPANISH_SPACED_REVIEW_ENABLED=True)
    def test_ratings_follow_intervals_in_browser_and_keep_legacy_due_date(self):
        self.save(self.cafe)
        path = self.cafe + "?phase=review"
        today = DUE
        for action, days in [
            ("review_recalled", 3), ("review_recalled", 7), ("review_recalled", 14),
            ("review_recalled", 14), ("review_hard", 1), ("review_recalled", 3),
        ]:
            with self.subTest(today=today, action=action), patch(
                "polskiflow.spanish_pilot.timezone.localdate", return_value=today
            ):
                review = self.client.get(path)
                self.assertContains(review, 'value="review_recalled"')
                self.assertContains(review, 'id="cafe-title"', count=1)
                self.assertContains(review, '<details class="study-answer review-reveal">')
                self.assertContains(review, 'class="study-actions review-rating"')
                self.assertContains(review, 'value="review_hard"')
                next_due = today + timedelta(days=days)
                result = self.client.post(path, {"action": action}, follow=True)
                self.assertRedirects(result, self.reviews)
                self.assertEqual(result.context["study_state"]["upcoming_lessons"][0]["due"], next_due)
                self.assertEqual(self.client.post(path, {"action": action}).status_code, 400)
                today = next_due

    @override_settings(SPANISH_SPACED_REVIEW_ENABLED=True)
    def test_rating_is_unavailable_for_early_review_even_with_flag(self):
        self.save(self.cafe)
        path = self.cafe + "?phase=review"
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=SAVED):
            self.assertNotContains(self.client.get(path), 'value="review_recalled"')
            self.assertEqual(self.client.post(path, {"action": "review_recalled"}).status_code, 400)

    @override_settings(SPANISH_SPACED_REVIEW_ENABLED=False)
    def test_legacy_review_survives_flag_rollback(self):
        self.save(self.cafe)
        path = self.cafe + "?phase=review"
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE):
            self.assertContains(self.client.get(path), 'value="reviewed"')
            self.assertEqual(self.client.post(path, {"action": "review_hard"}).status_code, 400)
            self.assertRedirects(self.client.post(path, {"action": "reviewed"}), self.reviews)

    @override_settings(SPANISH_SPACED_REVIEW_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True,
                       SUPABASE_URL="https://example.test", SUPABASE_ANON_KEY="fixture")
    def test_rated_review_uses_account_schedule_and_does_not_fall_back_on_failure(self):
        path = self.cafe + "?phase=review"
        account_due = DUE + timedelta(days=7)
        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DUE),
            patch("polskiflow.study_review_store.load_study_rows", return_value={"cafe": StudyRow("cafe", SAVED, DUE)}),
            patch("polskiflow.study_review_store.complete_study_review", side_effect=[
                None, StudyRow("cafe", SAVED, account_due, DUE),
            ]) as review,
        ):
            failed = self.client.post(path, {"action": "review_recalled"})
            self.assertContains(failed, 'value="review_recalled"', status_code=503)
            self.assertFalse(any(name.startswith("lingoflow_es_study") for name in failed.cookies))
            finished = self.client.post(path, {"action": "review_recalled"})
            self.assertRedirects(finished, self.reviews, fetch_redirect_response=False)
            review.assert_called_with("es", "00000000-0000-4000-8000-000000000001", "es",
                                      "cafe", DUE, rating="recalled")
