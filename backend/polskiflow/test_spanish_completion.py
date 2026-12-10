from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import BY_ID
from polskiflow.study_review_store import StudyRow


TODAY = date(2026, 12, 4)
TOMORROW = date(2026, 12, 5)


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishCompletionTests(TestCase):
    def setUp(self):
        session = patch("polskiflow.auth.authenticate_access_token", side_effect=lambda token: SupabaseUser(
            "00000000-0000-4000-8000-000000000001", "learner@example.test", token,
        ))
        session.start()
        self.addCleanup(session.stop)
        self.client.cookies[ACCESS_COOKIE] = "es"

    def path(self, lesson_id):
        return reverse(BY_ID[lesson_id].route)

    def finish(self, lesson_id):
        url = self.path(lesson_id)
        return self.client.post(url + "?phase=write", {"action": "finish"}, follow=True)

    def assert_followup(self, response, path):
        self.assertContains(response, f'href="{path}" data-spanish-followup', count=1)

    def test_first_finish_recommends_same_level_and_preserves_optional_save(self):
        result = self.finish("cafe")
        self.assert_followup(result, self.path("introductions"))
        self.assertContains(result, "Следующий урок · A1")
        self.assertContains(result, 'value="save"')
        self.assertContains(result, 'class="lesson-result-heading"')
        self.assertContains(result, 'class="secondary" type="submit" name="action" value="save"')
        self.assertContains(result, "spanish-lesson-result.css")
        self.assertContains(result, "Урок завершён")
        self.assertContains(result, result.context["labels"]["result"])
        self.assertContains(result, 'id="cafe-title"', count=1)
        self.assertContains(result, "data-spanish-finish-draft", count=1)
        self.assertNotContains(result, "lesson-step-panel")
        self.assertNotContains(result, "lesson-footer-actions")
        self.assertContains(result, f'href="{result.context["study_learn_url"]}" aria-label=')
        body = result.content.decode()
        self.assertLess(body.index('data-spanish-followup'), body.index('id="spanish-phrase-to-save"'))
        lesson = self.client.get(result.context["completion_followup"]["continue_url"])
        self.assertEqual(lesson.context["phase"], "start")
        self.assertIsNone(self.client.get(reverse("practice-hub")).context["study_state"]["lessons"][0]["due"])

    def test_return_to_summary_prefers_unfinished_followups(self):
        from polskiflow.spanish_interactive import interactive_storage_key

        start = self.finish("cafe")
        self.assertIn("from=lesson", start.context["lesson_bridge"]["url"])
        self.assertTrue(start.context["lesson_bridge"]["drill"])

        with patch("polskiflow.spanish_interactive.completed_interactive_keys", return_value={
            interactive_storage_key("cafe", "phrase_builder"),
        }):
            done_url = self.path("cafe") + "?phase=done"
            after_drill = self.client.get(done_url)
            self.assertNotContains(after_drill, "data-bridge-drill")
            self.assertContains(after_drill, 'href="/learn/es/reading/a1-en-el-cafe/?level=A1&amp;origin=lesson&amp;origin_id=cafe"')
            self.assertContains(after_drill, "data-bridge-reading")
            with patch("polskiflow.spanish_reading.completed_reading_ids", return_value={"a1-en-el-cafe"}):
                after_reading = self.client.get(done_url)
                self.assertNotContains(after_reading, "data-spanish-lesson-bridge")
                self.assert_followup(after_reading, self.path("introductions"))

    def test_completing_a1_offers_a2_and_skips_finished_lessons(self):
        self.finish("introductions")
        result = self.finish("cafe")
        self.assert_followup(result, self.path("directions"))
        result = self.finish("directions")
        self.assert_followup(result, self.path("shopping"))
        result = self.finish("shopping")
        self.assert_followup(result, self.path("time-transport"))
        result = self.finish("time-transport")
        for extra_a1 in ("a1-restaurant", "a1-hotel", "a1-pharmacy", "a1-family", "a1-weather-plans", "a1-taxi-airport", "a1-numbers-prices"):
            self.assert_followup(result, self.path(extra_a1))
            result = self.finish(extra_a1)
        self.assert_followup(result, self.path("a2-reschedule"))
        self.assertContains(result, "Следующий урок · A2")

    def test_a2_resumes_in_progress_lesson_and_never_redirects_to_a1(self):
        yesterday = self.path("a2-yesterday")
        self.client.post(yesterday, {"action": "start", "answer": "1"})
        result = self.finish("a2-reschedule")
        self.assert_followup(result, yesterday + "?phase=retry")
        self.assertContains(result, "Продолжить начатый урок · A2")
        self.assert_followup(self.finish("a2-yesterday"), self.path("a2-order-mixup"))
        self.assert_followup(self.finish("a2-order-mixup"), self.path("a2-pharmacy"))
        self.assert_followup(self.finish("a2-pharmacy"), self.path("a2-weekend-plans"))
        self.assert_followup(self.finish("a2-weekend-plans"), self.path("a2-hotel-luggage"))
        self.assert_followup(self.finish("a2-hotel-luggage"), self.path("a2-exchange-size"))
        self.assert_followup(self.finish("a2-exchange-size"), self.path("a2-train-cancelled"))
        self.assert_followup(self.finish("a2-train-cancelled"), self.path("a2-doctor-appointment"))
        self.assert_followup(self.finish("a2-doctor-appointment"), self.path("a2-apartment-repair"))
        self.assert_followup(self.finish("a2-apartment-repair"), self.path("a2-restaurant-allergy"))
        result = self.finish("a2-restaurant-allergy")
        self.assert_followup(result, reverse("practice-hub"))
        self.assertContains(result, "Все уроки этого уровня пройдены")
        self.assertNotContains(result, f'href="{self.path("cafe")}"')

    def test_save_keeps_followup_but_a_due_review_is_not_interrupted(self):
        url = self.path("cafe")
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=TODAY):
            self.finish("cafe")
            saved = self.client.post(url + "?phase=done", {"action": "save"}, follow=True)
            self.assert_followup(saved, self.path("introductions"))
            self.assertContains(saved, "spanish-lesson-result-scheduled")
            self.assertContains(saved, saved.context["due_label"])
            self.assertNotContains(saved, 'value="save"')
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=TOMORROW):
            review = self.client.get(url + "?phase=review", follow=True)
            self.assertContains(review, 'value="reviewed"')
            self.assertNotContains(review, "data-spanish-followup")
            self.assertNotContains(review, "spanish-lesson-result.css")

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://example.test", SUPABASE_ANON_KEY="fixture")
    def test_account_completions_are_used_and_missing_account_state_is_not_guessed(self):
        done = self.path("cafe") + "?phase=done"
        rows = {"cafe": StudyRow("cafe", TODAY), "introductions": StudyRow("introductions", TODAY)}
        with patch("polskiflow.study_review_store.load_study_rows", return_value=rows) as load:
            self.assert_followup(self.client.get(done), self.path("directions"))
            load.assert_called_once()
        with self.settings(STUDY_ACCOUNT_SYNC_ENABLED=False):
            self.finish("cafe")
        with patch("polskiflow.study_review_store.load_study_rows", return_value=None):
            result = self.client.get(done)
            self.assertEqual(result.context["phase"], "done")
            self.assertNotContains(result, "data-spanish-followup")

    def test_polish_selection_does_not_show_spanish_followup(self):
        self.finish("cafe")
        self.client.cookies[ACCESS_COOKIE] = "pl"
        result = self.client.get(self.path("cafe") + "?phase=done")
        self.assertNotContains(result, "data-spanish-followup")
        self.assertContains(result, "Вернуться к польскому")
        self.assertNotContains(result, "spanish-lesson-result.css")
        self.assertContains(result, "lesson-footer-actions")
