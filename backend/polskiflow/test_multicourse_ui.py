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
        self.assertNotContains(home, 'data-study-course-picker')
        profile_page = self.client.get(reverse("profile"))
        self.assertContains(profile_page, 'class="pill study-course-badge"', count=1)
        self.assertNotContains(profile_page, 'data-study-course-picker')
        for name in ("learn-hub", "practice-hub"):
            page = self.client.get(reverse(name))
            self.assertNotContains(page, 'class="pill study-course-badge"')
            self.assertContains(page, 'class="toolbar-course-pill"')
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
                self.assertContains(settings, f'study-course-setting" href="{reverse("study-language-preferences")}"', count=1)
                self.assertContains(settings, 'class="settings-interface-grid"')
                self.assertContains(settings, 'id="interface-language"')
                self.assertNotContains(settings, 'name="study_language"')

    def test_polish_primary_daily_action_has_no_separate_duration_column(self):
        self.sign_in("pl")
        screen = self.client.get(reverse("home"))
        self.assertNotContains(screen, 'data-study-course-picker')
        self.assertContains(screen, 'class="compact-button daily-action"')
        self.assertNotContains(screen, "daily-action-duration")
        self.assertContains(screen, "daily-secondary-actions")

    def test_spanish_account_shares_navigation_without_polish_sections(self):
        self.sign_in("es")
        for name in ("profile", "system-settings", "privacy"):
            screen = self.client.get(reverse(name))
            self.assertContains(screen, "account-navigation")
            self.assertContains(screen, f'href="{reverse(name)}" aria-current="page"')
            self.assertContains(screen, f'href="{reverse("learning-history")}"')
        self.assertContains(self.client.get(reverse("system-settings")), "study-course-setting")
        self.assertContains(self.client.get(reverse("system-settings")), 'name="daily_reminder_enabled"')
        self.assertContains(self.client.get(reverse("system-settings")), 'name="daily_goal_minutes"')

    def test_polish_keeps_progress_and_reminders_with_same_account_navigation(self):
        self.sign_in("pl")
        self.assertContains(self.client.get(reverse("system-settings")), "study-course-setting")
        self.assertContains(self.client.get(reverse("profile")), f'href="{reverse("learning-history")}"')
        self.assertContains(self.client.get(reverse("system-settings")), 'name="daily_reminder_enabled"')

    def test_study_mode_context_resolves_real_active_level(self):
        from django.test import RequestFactory
        from polskiflow.study_mode import study_mode_context

        rf = RequestFactory()
        req = rf.get("/")
        req.supabase_user = SupabaseUser("u-es", "es@example.test", "es", spanish_level="B2")
        req.supabase_access_token = "tok"
        ctx = study_mode_context(req)
        self.assertEqual(ctx["study_mode"]["selected_level"], "B2")

    def test_complete_study_review_supports_en_it_progressive_ratings_with_fallback(self):
        from datetime import date
        from polskiflow.study_review_store import StudyRow, complete_study_review

        today = date(2027, 1, 1)
        expected = StudyRow("en-a1-cafe-reading", today, date(2027, 1, 4), today)
        with patch("polskiflow.study_review_store._action", return_value=expected) as mock_action:
            res = complete_study_review("tok", "u1", "en", "en-a1-cafe-reading", today, rating="recalled")
            self.assertEqual(res, expected)
            mock_action.assert_called_once_with("tok", "u1", "en", "en-a1-cafe-reading", "review_recalled", today)

        fallback_row = StudyRow("cafe-takeaway", today, date(2027, 1, 2), today)
        with patch("polskiflow.study_review_store._action", side_effect=[None, fallback_row]) as mock_action:
            res = complete_study_review("tok", "u1", "it-pilot", "cafe-takeaway", today, rating="recalled")
            self.assertEqual(res, fallback_row)
            self.assertEqual(mock_action.call_count, 2)
            self.assertEqual(mock_action.call_args_list[1].args[4], "review")

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True)
    def test_english_progress_journal_includes_drills_and_defaults_to_30_days(self):
        from datetime import date
        from polskiflow.study_review_store import StudyRow

        self.sign_in("en")
        today = date.today()
        rows = {
            "drill-grammar-a1": StudyRow("drill-grammar-a1", completed_on=today),
            "word-deck-food": StudyRow("word-deck-food", completed_on=today),
        }
        with patch("polskiflow.package_course_views.load_study_rows", return_value=rows):
            res = self.client.get(reverse("learning-history"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context["period"], "30")
        activity_ids = [item["id"] for item in res.context["activities"]]
        self.assertIn("drill-grammar-a1", activity_ids)
        self.assertIn("word-deck-food", activity_ids)
