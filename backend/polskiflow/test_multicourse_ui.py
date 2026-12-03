from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
class MulticourseUITests(TestCase):
    def sign_in(self, study_language):
        auth = patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "00000000-0000-4000-8000-000000000001", "learner@example.test", study_language,
        ))
        auth.start()
        self.addCleanup(auth.stop)
        self.client.cookies[ACCESS_COOKIE] = "fixture"

    def test_spanish_has_full_link_cards_and_native_radio_labels(self):
        self.sign_in("es")
        for lesson in ("cafe", "introductions", "directions"):
            url = reverse(f"spanish-{lesson}-pilot")
            catalog = self.client.get(reverse("learn-hub"))
            self.assertContains(catalog, f'<a class="task-card study-row" href="{url}">')
            screen = self.client.get(url)
            self.assertContains(screen, 'aria-labelledby="cafe-title"')
            self.assertContains(screen, 'name="answer"', count=2)
            self.assertContains(screen, '<span lang="es">', count=2)
        self.assertNotContains(self.client.get(reverse("help-center")), 'href="/beta/"')
        self.assertContains(self.client.get(reverse("beta-center")), 'name="return_to" value="/beta/"')

    def test_spanish_account_shares_navigation_without_polish_sections(self):
        self.sign_in("es")
        for name in ("profile", "system-settings", "account-security"):
            screen = self.client.get(reverse(name))
            self.assertContains(screen, "account-navigation")
            self.assertContains(screen, f'href="{reverse(name)}" aria-current="page"')
            self.assertNotContains(screen, f'href="{reverse("learning-history")}"')
        self.assertContains(self.client.get(reverse("profile")), "study-course-setting")
        self.assertNotContains(self.client.get(reverse("system-settings")), 'name="daily_reminder_enabled"')

    def test_polish_keeps_progress_and_reminders_with_same_account_navigation(self):
        self.sign_in("pl")
        self.assertContains(self.client.get(reverse("profile")), "study-course-setting")
        self.assertContains(self.client.get(reverse("profile")), f'href="{reverse("learning-history")}"')
        self.assertContains(self.client.get(reverse("system-settings")), 'name="daily_reminder_enabled"')
