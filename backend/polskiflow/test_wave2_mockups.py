from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser


class Wave2MockupsTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        self.auth_patch = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("user-wave2", "learner@example.test"),
        )
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)
        self.dashboard = SimpleNamespace(
            available=True,
            level="A1",
            all_completed_lesson_ids={"greetings"},
            recent_completion_results=[
                {
                    "lesson_id": "grammar",
                    "cards_known": 3,
                    "cards_total": 5,
                    "completed_at": "2026-12-18T10:00:00+00:00",
                }
            ],
        )

    @patch("polskiflow.course_skills_views.load_dashboard_progress")
    def test_course_skills_map_renders_accuracy_and_weakest_action(self, load_progress):
        load_progress.return_value = self.dashboard
        response = self.client.get(reverse("course-skills"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="course-mode-tabs"')
        self.assertContains(response, "Точность по грамматическим навыкам")
        self.assertContains(response, "Стоит повторить")
        self.assertContains(response, "Закрепить слабый навык")
