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
        for lesson in ("cafe", "introductions", "directions", "shopping", "time-transport"):
            url = reverse(f"spanish-{lesson}-pilot")
            catalog = self.client.get(reverse("learn-hub"))
            self.assertContains(catalog, f'<a class="task-card study-row" href="{url}">')
            screen = self.client.get(url)
            self.assertContains(screen, 'aria-labelledby="cafe-title"')
            self.assertContains(screen, 'name="answer"', count=3)
            self.assertContains(screen, '<span lang="es">', count=3)
        self.assertNotContains(self.client.get(reverse("help-center")), 'href="/beta/"')
        self.assertRedirects(self.client.get(reverse("beta-center")), "/help/", fetch_redirect_response=False)

    def test_spanish_reuses_course_badge_and_audio_control_row(self):
        self.sign_in("es")
        home = self.client.get(reverse("home"))
        self.assertContains(home, 'class="pill study-course-badge study-course-picker"', count=1)
        self.assertContains(home, f'href="{reverse("study-language-preferences")}" data-study-course-picker', count=1)
        for name in ("learn-hub", "practice-hub", "profile"):
            page = self.client.get(reverse(name))
            self.assertContains(page, 'class="pill study-course-badge"', count=1)
            self.assertNotContains(page, 'data-study-course-picker')
        lesson = self.client.get(reverse("spanish-cafe-pilot"))
        self.assertContains(lesson, '<p class="eyebrow">Испанский A1</p>', html=True)
        self.assertNotContains(lesson, 'class="pill study-course-badge"')
        self.assertContains(lesson, 'class="study-audio" data-spanish-audio-controls hidden')
        self.assertContains(lesson, 'data-spanish-rate="0.72"')

    def test_profile_keeps_study_language_and_interface_language_separate(self):
        for code, name, tabs in (("pl", "Польский", 4), ("es", "Испанский", 4)):
            with self.subTest(code=code):
                self.sign_in(code)
                profile = self.client.get(reverse("profile"))
                self.assertNotContains(profile, "study-course-setting")
                self.assertContains(profile, f"{name} ·")
                self.assertNotContains(profile, 'id="interface-language"')
                account_nav = profile.content.decode().split('<nav class="account-navigation', 1)[1].split('</nav>', 1)[0]
                self.assertEqual(account_nav.count('class="ui-icon"'), tabs)
                settings = self.client.get(reverse("system-settings"))
                self.assertContains(settings, f'class="task-card study-row study-course-setting" href="{reverse("study-language-preferences")}"', count=1)
                self.assertContains(settings, 'class="settings-interface-grid"')
                self.assertContains(settings, 'id="interface-language"')
                self.assertNotContains(settings, 'name="study_language"')

    def test_polish_primary_daily_action_has_no_separate_duration_column(self):
        self.sign_in("pl")
        screen = self.client.get(reverse("home"))
        self.assertContains(screen, 'class="pill study-course-badge study-course-picker"', count=1)
        self.assertContains(screen, f'href="{reverse("study-language-preferences")}" data-study-course-picker', count=1)
        self.assertContains(screen, 'class="compact-button daily-action"')
        self.assertNotContains(screen, "daily-action-duration")
        self.assertContains(screen, "daily-secondary-actions")

    def test_spanish_account_shares_navigation_without_polish_sections(self):
        self.sign_in("es")
        for name in ("profile", "system-settings", "account-security"):
            screen = self.client.get(reverse(name))
            self.assertContains(screen, "account-navigation")
            self.assertContains(screen, f'href="{reverse(name)}" aria-current="page"')
            self.assertContains(screen, f'href="{reverse("learning-history")}"')
        self.assertContains(self.client.get(reverse("system-settings")), "study-course-setting")
        self.assertNotContains(self.client.get(reverse("system-settings")), 'name="daily_reminder_enabled"')

    def test_polish_keeps_progress_and_reminders_with_same_account_navigation(self):
        self.sign_in("pl")
        self.assertContains(self.client.get(reverse("system-settings")), "study-course-setting")
        self.assertContains(self.client.get(reverse("profile")), f'href="{reverse("learning-history")}"')
        self.assertContains(self.client.get(reverse("system-settings")), 'name="daily_reminder_enabled"')
