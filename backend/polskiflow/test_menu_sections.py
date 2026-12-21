from unittest.mock import patch

from django.test import TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import CompletionHistoryPage, DashboardProgress


class MenuSectionTests(TestCase):
    def test_account_navigation_links_existing_owner_pages_and_marks_current_page(self):
        import re
        paths = ("/profile/", "/settings/", "/privacy/")
        for language in ("ru", "pl", "en"):
            self.client.cookies["django_language"] = language
            self.assertNotContains(self.client.get("/history/"), 'class="account-navigation')
            for path in paths:
                with self.subTest(language=language, path=path):
                    response = self.client.get(path)
                    navigation = re.search(r'<nav class="account-navigation".*?</nav>', response.content.decode(), re.S).group()
                    self.assertEqual(navigation.count('aria-current="page"'), 1)
                    self.assertIn(f'href="{path}" aria-current="page"', navigation)
                    for target in paths:
                        self.assertEqual(navigation.count(f'href="{target}"'), 1)
                    self.assertEqual(navigation.count('href="/help/'), 1)

    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        dashboard = DashboardProgress("Learner", "A1", 2, frozenset(), True)
        for target, value in (
            ("polskiflow.auth.authenticate_access_token", SupabaseUser("user-1", "learner@example.com")),
            ("polskiflow.auth_views.load_dashboard_progress", dashboard),
            ("polskiflow.history_views.load_dashboard_progress", dashboard),
            ("polskiflow.history_views.load_personal_words", []),
            ("polskiflow.history_views.load_completion_history", CompletionHistoryPage((), True, False, False, 1)),
            ("polskiflow.auth_views.load_reminder_preferences", {"daily_reminder_enabled": False, "reminder_time": "19:00", "timezone": "Europe/Warsaw"}),
        ):
            mocked = patch(target, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_controls_and_progress_have_one_owner_section(self):
        pages = {path: self.client.get(path) for path in (
            "/profile/", "/settings/", "/history/", "/privacy/", "/help/",
        )}
        owners = {
            'name="display_name"': "/profile/",
            'name="level"': "/settings/",
            'id="interface-language"': "/settings/",
            'data-theme-select aria-label=': "/settings/",
            'name="daily_reminder_enabled"': "/settings/",
            'id="achievements-title"': "/history/",
            'id="progress-title"': "/history/",
            'name="current_password"': "/profile/",
            'href="/profile/export/"': "/profile/",
            'href="/account/delete/"': "/profile/",
            'href="/sources/"': "/help/",
        }
        for marker, owner in owners.items():
            for path, response in pages.items():
                with self.subTest(marker=marker, path=path):
                    self.assertEqual(response.status_code, 200)
                    if path == owner:
                        self.assertContains(response, marker, count=1)
                    else:
                        self.assertNotContains(response, marker)
        menu = pages["/profile/"].content.decode().split('class="user-menu-popover">', 1)[1].split('</details>', 1)[0]
        self.assertEqual(menu.count('class="user-menu-link"'), 3)
        self.assertEqual(menu.count('class="user-menu-action"'), 1)
        self.assertNotIn('<details', menu)

    def test_avatar_marks_progress_current_and_keeps_help_separate(self):
        for path, target in (("/settings/", "/settings/"), ("/help/?from=/reading/", "/help/?from=/help/")):
            with self.subTest(path=path):
                page = self.client.get(path)
                menu = page.content.decode().split('class="user-menu-popover">', 1)[1].split('</details>', 1)[0]
                self.assertIn(f'href="{target}" aria-current="page"', menu)
                self.assertEqual(menu.count('aria-current="page"'), 1)
                self.assertIn('<small class="user-email">learner@example.com</small>', menu)
        help_page = self.client.get("/help/?from=/reading/")
        self.assertContains(help_page, 'href="/feedback/?from=/reading/"')

    @patch("polskiflow.auth_views.save_profile_settings")
    @patch("polskiflow.auth_views.save_reminder_preferences", return_value=True)
    def test_system_settings_save_reminders_without_writing_profile(self, reminders, profile):
        response = self.client.post("/settings/", {
            "form_action": "reminders", "daily_reminder_enabled": "on", "reminder_time": "08:30",
        })
        self.assertContains(response, "Настройки напоминаний сохранены")
        reminders.assert_called_once_with("access", "user-1", True, "08:30", "Europe/Warsaw")
        profile.assert_not_called()
        self.assertEqual(self.client.post("/settings/", {"form_action": "unknown"}).status_code, 405)
        profile.assert_not_called()

    @patch("polskiflow.auth_views.update_polish_exam_goal")
    def test_exam_recommendations_have_one_control_and_validate_before_saving(self, update):
        response = self.client.get("/settings/")
        self.assertContains(response, 'name="polish_exam_goal"', count=1)
        self.assertContains(response, 'id="exam-preference"')
        self.assertNotContains(self.client.get("/profile/"), 'name="polish_exam_goal"')
        self.assertEqual(self.client.post("/settings/", {
            "form_action": "polish_exam_goal", "polish_exam_goal": "invalid",
        }).status_code, 400)
        update.assert_not_called()
        response = self.client.post("/settings/", {
            "form_action": "polish_exam_goal", "polish_exam_goal": "on",
        })
        self.assertRedirects(response, "/settings/#exam-preference", fetch_redirect_response=False)
        update.assert_called_once_with("access", True)

    def test_new_sections_require_login(self):
        self.client.cookies.clear()
        for path in ("/settings/", "/help/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 302)
