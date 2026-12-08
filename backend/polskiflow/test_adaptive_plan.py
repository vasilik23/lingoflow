from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from polskiflow.adaptive_plan import build_adaptive_recommendation
from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress


class AdaptivePlanTests(TestCase):
    def setUp(self):
        self.lesson_map = {
            "words": {"id": "words", "title": "Базовые слова"},
            "grammar": {"id": "grammar", "title": "Глагол być"},
        }

    def test_prioritizes_weak_recent_lesson_below_70_percent(self):
        dashboard = DashboardProgress(
            display_name="Anna",
            level="A1",
            streak_days=2,
            completed_lesson_ids=frozenset(),
            recent_completion_results=(
                {"lesson_id": "words", "plan_date": "2026-12-06", "cards_total": 10, "cards_known": 9},
                {"lesson_id": "grammar", "plan_date": "2026-12-07", "cards_total": 10, "cards_known": 5},
            ),
            available=True,
        )
        rec = build_adaptive_recommendation(
            dashboard=dashboard,
            lesson_map=self.lesson_map,
            mistake_count=5,
            due_words=8,
            locale="ru",
        )
        self.assertIsNotNone(rec)
        self.assertEqual(rec["kind"], "weak_lesson")
        self.assertEqual(rec["lesson_id"], "grammar")
        self.assertEqual(rec["accuracy_percent"], 50)
        self.assertEqual(rec["url"], reverse("lesson", args=["grammar"]))

    def test_improved_latest_attempt_clears_weak_lesson_nudge(self):
        dashboard = DashboardProgress(
            display_name="Anna",
            level="A1",
            streak_days=2,
            completed_lesson_ids=frozenset(),
            recent_completion_results=(
                {"lesson_id": "grammar", "plan_date": "2026-12-06", "cards_total": 10, "cards_known": 4},
                {"lesson_id": "grammar", "plan_date": "2026-12-08", "cards_total": 10, "cards_known": 8},
            ),
            available=True,
        )
        rec = build_adaptive_recommendation(
            dashboard=dashboard,
            lesson_map=self.lesson_map,
            mistake_count=0,
            due_words=0,
            locale="en",
        )
        self.assertIsNone(rec)

    def test_falls_back_to_mistakes_then_due_words(self):
        dashboard = DashboardProgress(display_name="Anna", level="A1", streak_days=2, completed_lesson_ids=frozenset(), available=True)
        rec_m = build_adaptive_recommendation(
            dashboard=dashboard,
            lesson_map=self.lesson_map,
            mistake_count=4,
            recommended_focus={"id": "cases", "title": "Падежи", "count": 4},
            due_words=10,
            locale="pl",
        )
        self.assertEqual(rec_m["kind"], "mistakes")
        self.assertIn("focus=cases", rec_m["url"])

        rec_w = build_adaptive_recommendation(
            dashboard=dashboard,
            lesson_map=self.lesson_map,
            mistake_count=1,
            due_words=6,
            locale="en",
        )
        self.assertEqual(rec_w["kind"], "due_words")
        self.assertIn(reverse("dictionary-practice"), rec_w["url"])

    def test_home_renders_adaptive_plan_banner_for_weak_lesson_across_locales(self):
        user = SupabaseUser("u-ra05", "ra05@example.com", study_language="pl")
        self.client.cookies[ACCESS_COOKIE] = "token-ra05"
        dashboard = DashboardProgress(
            display_name="Anna",
            level="A1",
            streak_days=3,
            completed_lesson_ids=frozenset({"words"}),
            all_completed_lesson_ids=frozenset({"words", "grammar"}),
            recent_completion_results=(
                {"lesson_id": "grammar", "plan_date": "2026-12-07", "cards_total": 10, "cards_known": 5},
            ),
            available=True,
        )
        with patch("polskiflow.auth.authenticate_access_token", return_value=user), \
             patch("polskiflow.auth_views.load_dashboard_progress", return_value=dashboard), \
             patch("polskiflow.auth_views.load_personal_words", return_value=()), \
             patch("polskiflow.auth_views.load_latest_lesson_draft", return_value=None), \
             patch("polskiflow.auth_views.load_mistakes", return_value=()):
            for locale, expected in (
                ("ru", "Адаптация плана · слабая тема"),
                ("pl", "Adaptacja planu · słabszy temat"),
                ("en", "Adaptive plan · weak topic"),
            ):
                with self.subTest(locale=locale):
                    self.client.cookies["django_language"] = locale
                    res = self.client.get(reverse("home"))
                    self.assertEqual(res.status_code, 200)
                    self.assertContains(res, 'data-adaptive-plan data-adaptive-kind="weak_lesson"')
                    self.assertContains(res, expected)
