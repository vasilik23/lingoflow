from datetime import date, datetime, time, timedelta, timezone
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress
from polskiflow.study_review_store import StudyRow

DAY = date(2026, 12, 12)
OWNER = "00000000-0000-4000-8000-000000000001"
PL_A2 = "a2-paczka-reading-check"
PL_B1 = "b1trip-reading-check"


def completion(lesson_id, days_ago):
    return {"lesson_id": lesson_id, "plan_date": (DAY - timedelta(days=days_ago)).isoformat(),
            "cards_total": 5, "cards_known": 5}


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class PracticalRepeatTests(TestCase):
    def setUp(self):
        auth = patch("polskiflow.auth.authenticate_access_token", side_effect=lambda token: SupabaseUser(
            OWNER, "fixture@example.test", token,
        ))
        self.addCleanup(auth.stop)
        auth.start()

    def polish_today(self, level, rows, *, available=True):
        self.client.cookies[ACCESS_COOKIE] = "pl"
        with (
            patch("polskiflow.auth_views.timezone.now", return_value=datetime.combine(DAY, time(12), timezone.utc)),
            patch("polskiflow.auth_views.load_dashboard_progress", return_value=DashboardProgress(
                "Fixture", level, 0, frozenset(), available,
                all_completed_lesson_ids=frozenset(r["lesson_id"] for r in rows),
                recent_completion_results=tuple(rows),
            )),
            patch("polskiflow.auth_views.load_personal_words", return_value=[]),
            patch("polskiflow.auth_views.load_mistakes", return_value=[]),
            patch("polskiflow.auth_views.load_latest_lesson_draft", return_value=None),
        ):
            return self.client.get(reverse("home"))

    def test_polish_a2_and_b1_take_existing_scenario_without_changing_plan(self):
        for level, lesson_id in (("A2", PL_A2), ("B1", PL_B1)):
            with self.subTest(level=level):
                response = self.polish_today(level, [completion(PL_A2, 3), completion(PL_B1, 7)])
                path = reverse("lesson", args=[lesson_id])
                self.assertContains(response, f'data-practical-repeat href="{path}"', count=1)
                self.assertNotEqual(response.context["daily_start_task"]["id"], lesson_id)
                with patch("polskiflow.lesson_views.load_lesson_draft", return_value=None):
                    self.assertContains(self.client.get(path), 'id="lesson-flow"')

    def test_polish_does_not_repeat_recent_retake_expired_future_hidden_or_other_level(self):
        for level, rows, available in (
            ("A2", [completion(PL_A2, 4), completion(PL_A2, 0)], True),
            ("A2", [completion(PL_A2, 2), completion(PL_A2, -1)], True),
            ("A2", [completion(PL_A2, 8), completion(PL_B1, 4)], True),
            ("A1", [completion(PL_A2, 4)], True),
            ("A2", [completion(PL_A2, 4)], False),
        ):
            with self.subTest(level=level, rows=rows, available=available):
                self.assertNotContains(self.polish_today(level, rows, available=available), "data-practical-repeat")

    def test_spanish_a2_offer_clears_after_roleplay_without_touching_phrase_review(self):
        self.client.cookies[ACCESS_COOKIE] = "es"
        lesson_id = "a2-reschedule"
        lesson = reverse("spanish-a2-reschedule")
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY - timedelta(days=4)):
            self.assertEqual(self.client.post(lesson + "?phase=write", {"action": "finish"}).status_code, 302)
            self.assertEqual(self.client.post(lesson + "?phase=done", {"action": "save"}).status_code, 302)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY):
            response = self.client.get(reverse("home"))
            self.assertContains(response, "data-practical-repeat", count=1)
            state = response.context["study_state"]
            self.assertEqual(state["practical_repeat"]["level"], "A2")
            self.assertEqual(state["due_lessons"][0]["id"], lesson_id)
            scenario = self.client.get(state["practical_repeat"]["url"])
            self.assertEqual(scenario.status_code, 200)
            self.assertEqual(scenario.context["exercise_kind"], "roleplay")
            completed = self.client.post(reverse("spanish-interactive-complete", args=[lesson_id, "roleplay"]))
            self.assertEqual(completed.status_code, 200)
            after = self.client.get(reverse("home"))
            self.assertNotContains(after, "data-practical-repeat")
            self.assertEqual(after.context["study_state"]["due_lessons"], state["due_lessons"])

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://example.test", SUPABASE_ANON_KEY="fixture")
    def test_spanish_b1_synced_date_and_language(self):
        self.client.cookies[ACCESS_COOKIE] = "es"
        self.client.cookies["django_language"] = "en"
        lesson = "b1-job-interview"
        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY),
            patch("polskiflow.study_review_store.load_study_rows",
                  return_value={lesson: StudyRow(lesson, DAY - timedelta(days=3))}),
            patch("polskiflow.spanish_level.spanish_level_preference", return_value="B1"),
        ):
            response = self.client.get(reverse("home"))
            self.assertContains(response, "data-practical-repeat", count=1)
            candidate = response.context["study_state"]["practical_repeat"]
            self.assertEqual(candidate["level"], "B1")
            self.assertEqual(candidate["label"], "Revisit the scenario")
            self.assertContains(response, f'href="{candidate["url"]}"', count=1)
            self.assertEqual(self.client.get(candidate["url"]).context["exercise_kind"], "roleplay")

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://example.test", SUPABASE_ANON_KEY="fixture")
    def test_spanish_does_not_infer_completion_from_queue_or_invalid_timing(self):
        self.client.cookies[ACCESS_COOKIE] = "es"
        lesson = "b1-job-interview"
        for rows, selected_level in (
            ({lesson: StudyRow(lesson, None, DAY - timedelta(days=4))}, "B1"),
            ({lesson: StudyRow(lesson, DAY - timedelta(days=2))}, "B1"),
            ({lesson: StudyRow(lesson, DAY + timedelta(days=1))}, "B1"),
            ({lesson: StudyRow(lesson, DAY - timedelta(days=8))}, "B1"),
            ({lesson: StudyRow(lesson, DAY - timedelta(days=4))}, "A2"),
            (None, "B1"),
        ):
            with (
                self.subTest(rows=rows, selected_level=selected_level),
                patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY),
                patch("polskiflow.study_review_store.load_study_rows", return_value=rows),
                patch("polskiflow.spanish_level.spanish_level_preference", return_value=selected_level),
            ):
                self.assertNotContains(self.client.get(reverse("home")), "data-practical-repeat")
