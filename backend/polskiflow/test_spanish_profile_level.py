from dataclasses import replace
from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseAuthError, SupabaseUser, update_spanish_level
from polskiflow.spanish_level import SPANISH_LEVEL_METADATA


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True,
                   SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
                   STUDY_ACCOUNT_SYNC_ENABLED=False)
class SpanishProfileLevelTests(TestCase):
    def setUp(self):
        self.user = SupabaseUser("owner", "learner@example.test", "es")
        self.authenticate = patch("polskiflow.auth.authenticate_access_token")
        self.auth = self.authenticate.start()
        self.addCleanup(self.authenticate.stop)
        self.auth.return_value = self.user
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        self.form = {"form_action": "spanish_level", "spanish_level": "B1"}

    def test_mobile_settings_uses_a_styled_native_level_select(self):
        for locale in ("ru", "pl", "en"):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                self.assertNotContains(self.client.get("/profile/"), 'name="spanish_level"')
                profile = self.client.get("/settings/")
                self.assertContains(profile, "/static/polskiflow/study-profile-level.css?")
                self.assertContains(profile, 'class="study-profile-level-select"')
                self.assertContains(profile, 'for="profile-spanish-level"')
                self.assertContains(profile, 'aria-describedby="spanish-level-help"')
                self.assertContains(profile, 'name="spanish_level"')
                self.assertContains(profile, 'href="/learn/es/diagnostic/"', count=1)
                self.assertContains(profile, 'value="" selected')

    @patch("polskiflow.auth_views.update_spanish_level")
    def test_profile_save_takes_effect_even_if_current_token_metadata_is_stale(self, save):
        response = self.client.post("/settings/", self.form)
        self.assertRedirects(response, "/settings/?spanish_level_saved=1#spanish-level-setting", fetch_redirect_response=False)
        save.assert_called_once_with("fixture", "B1")
        self.assertContains(self.client.get("/settings/"), '<option value="B1" selected>B1</option>', html=True)
        for route in ("/learn/", "/learn/?level=A1"):
            page = self.client.get(route)
            self.assertContains(page, 'data-spanish-learn-shelf="B1"')
            self.assertNotContains(page, "spanish-level-tabs")
            self.assertEqual(page.context["learn_next"]["level"], "B1")
        practice = self.client.get("/practice/?view=exercises&interactive_level=A2")
        self.assertEqual(practice.context["interactive"]["selected_level"], "B1")
        self.assertNotContains(practice, "practice-level-selector")
        reading = self.client.get("/learn/es/reading/?level=A1")
        self.assertEqual(reading.context["selected_level"], "B1")
        self.assertEqual({item["level"] for item in reading.context["readings"]}, {"B1"})
        self.assertNotContains(reading, "level-filter-pills")
        today = self.client.get("/")
        self.assertEqual(today.context["study_state"]["next_lesson"]["level"], "B1")
        self.assertEqual(today.context["study_state"]["next_interactive"]["level"], "B1")

    @patch("polskiflow.auth_views.update_spanish_level")
    def test_receipt_is_bound_to_owner_and_token_and_auto_can_be_restored(self, save):
        self.client.post("/profile/", self.form)
        self.auth.return_value = replace(self.user, id="other", spanish_level="A2")
        self.assertEqual(self.client.get("/learn/").context["learn_section"]["level"], "A2")
        self.auth.return_value = replace(self.user, spanish_level="A2")
        self.client.cookies[ACCESS_COOKIE] = "renewed"
        self.assertEqual(self.client.get("/learn/").context["learn_section"]["level"], "A2")
        reset = self.client.post("/profile/", {**self.form, "spanish_level": ""})
        self.assertEqual(reset.status_code, 302)
        save.assert_called_with("renewed", "")
        self.assertEqual(self.client.get("/learn/").context["learn_section"]["level"], "A1")

    @patch("polskiflow.auth_views.save_profile_settings")
    @patch("polskiflow.auth_views.update_spanish_level")
    def test_invalid_values_offline_and_polish_posts_do_not_write_other_preferences(self, save, save_polish):
        self.assertEqual(self.client.post("/profile/", {**self.form, "spanish_level": "C2"}).status_code, 400)
        save.assert_not_called()
        save.side_effect = SupabaseAuthError("offline")
        failed = self.client.post("/profile/", self.form)
        self.assertContains(failed, 'role="alert"', status_code=503)
        self.assertEqual(self.client.get("/learn/").context["learn_section"]["level"], "A1")
        self.auth.return_value = replace(self.user, study_language="pl", spanish_level="B1")
        self.assertEqual(self.client.post("/profile/", self.form).status_code, 409)
        save_polish.assert_not_called()

    def test_scheduled_reviews_survive_other_saved_course_levels(self):
        self.auth.return_value = replace(self.user, spanish_level="B1")
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 4)):
            self.client.post("/pilot/es/a1/cafe/?phase=write", {"action": "finish"})
            self.client.post("/pilot/es/a1/cafe/?phase=done", {"action": "save"})
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 5)):
            self.assertContains(self.client.get("/"), "Повторить · 1")
            queue = self.client.get("/practice/?view=reviews")
            self.assertEqual(queue.context["study_state"]["due_lessons"][0]["level"], "A1")

    @patch("polskiflow.auth._auth_request")
    def test_auth_update_writes_one_account_metadata_field_and_checks_echo(self, request):
        request.return_value = {"user_metadata": {SPANISH_LEVEL_METADATA: "B1", "lingoflow_study_language": "es"}}
        update_spanish_level("fixture", "B1")
        request.assert_called_once_with("/auth/v1/user", {"data": {SPANISH_LEVEL_METADATA: "B1"}},
                                        access_token="fixture", method="PUT")
        request.return_value = {"user_metadata": {SPANISH_LEVEL_METADATA: "A1"}}
        with self.assertRaises(SupabaseAuthError):
            update_spanish_level("fixture", "B1")
