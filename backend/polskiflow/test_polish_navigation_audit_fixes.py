from unittest.mock import patch

from django.test import TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseAuthError, SupabaseUser
from polskiflow.learning.models import Question
from polskiflow.learning.templatetags.ui import navigation_section
from polskiflow.progress_store import DashboardProgress


class PolishNavigationAuditTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        auth_patch = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("learner", "learner@example.test"),
        )
        self.auth = auth_patch.start()
        self.addCleanup(auth_patch.stop)

    def test_secondary_pages_keep_a_primary_tab_active(self):
        for route in ("mistake-notebook", "mistake-practice"):
            self.assertEqual(navigation_section(route), "practice")
        for route in (
            "learning-space", "saved-learning", "lesson-notes", "collections", "collection-action",
            "spanish-introductions-pilot", "spanish-directions-pilot",
        ):
            self.assertEqual(navigation_section(route), "learn")
        page = self.client.get("/mistakes/")
        self.assertContains(page, 'href="/practice/" class="nav-link active"')

    def test_materials_card_has_a_visible_entry_in_learn(self):
        page = self.client.get("/learn/")
        self.assertContains(page, 'class="card learning-space-card" href="/my-learning/"')
        self.assertContains(page, "Мои материалы")
        self.assertContains(page, 'class="nav-link ', count=3)

    def test_level_picker_is_outside_advanced_filters(self):
        response = self.client.get("/course/?level=B2")
        self.assertContains(response, '?level=B2" aria-current="page"')
        html = response.content.decode()
        self.assertLess(html.index('class="course-levels"'), html.index('class="card filter-panel"'))

    def test_practice_keeps_repeat_section_first_and_never_uses_an_extra_tab(self):
        response = self.client.get("/practice/")
        self.assertContains(response, 'class="nav-link ', count=3)
        html = response.content.decode()
        self.assertLess(html.index('id="daily-review"'), html.index('href="/listening/"'))
        self.assertContains(response, 'href="/dictionary/practice/"', count=1)
        self.assertContains(response, 'href="/mistakes/"', count=1)

    def test_daily_repeat_shows_the_combined_count_only_when_available(self):
        question = Question.objects.get(lesson_id="bio-reading-check", position=0)
        mistake = {"lesson_id": question.lesson_id, "question_position": question.position}
        word = {"id": "test-word", "word": "poznaję", "translation": "знакомлюсь"}
        future_word = {**word, "id": "future", "next_review_date": "2099-12-01"}
        with patch("polskiflow.auth_views.load_personal_words", return_value=[word, future_word]) as load_words, patch(
            "polskiflow.auth_views.load_mistakes", return_value=[mistake, mistake],
        ):
            self.assertContains(self.client.get("/"), 'href="/practice/#daily-review"')
            self.assertContains(self.client.get("/"), "Повторить · 2")
            self.assertContains(self.client.get("/practice/"), "Повторить · 2")
            load_words.return_value = None
            self.assertNotContains(self.client.get("/"), "Повторить ·")
            self.assertNotContains(self.client.get("/practice/"), "Повторить ·")

    def test_exam_on_today_is_opt_in_not_a_side_effect_of_b1_level(self):
        dashboard = DashboardProgress("Learner", "B1", 0, frozenset(), True)
        with patch("polskiflow.auth_views.load_dashboard_progress", return_value=dashboard):
            self.assertNotContains(self.client.get("/"), 'class="muted today-exam-link"')
            self.assertContains(self.client.get("/practice/"), 'href="/exam/b1/"')
            self.auth.return_value = SupabaseUser(
                "learner", "learner@example.test", polish_exam_goal=True,
            )
            self.assertContains(self.client.get("/"), 'class="muted today-exam-link"')
            self.assertContains(self.client.get("/practice/"), 'value="off"')

    @patch("polskiflow.auth_views.update_polish_exam_goal")
    def test_practice_uses_the_dedicated_exam_preference_submission(self, update):
        response = self.client.post("/practice/", {
            "form_action": "polish_exam_goal", "polish_exam_goal": "on",
        })
        self.assertRedirects(response, "/practice/", fetch_redirect_response=False)
        update.assert_called_once_with("fixture", True)

    @patch("polskiflow.auth_views.update_polish_exam_goal", side_effect=SupabaseAuthError("unavailable"))
    def test_exam_preference_error_is_visible_after_returning_to_practice(self, update):
        response = self.client.post("/practice/", {
            "form_action": "polish_exam_goal", "polish_exam_goal": "off",
        }, follow=True)
        self.assertContains(response, 'role="alert"')
        self.assertContains(response, "Не удалось сохранить настройки.")
