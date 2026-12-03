from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseAuthError, SupabaseUser, sign_up, update_study_language

PL_USER = SupabaseUser("owner", "learner@example.test")
ES_USER = SupabaseUser("owner", "learner@example.test", "es")


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
)
class StudyModeTests(TestCase):
    def setUp(self):
        self.selector = reverse("study-language-preferences")
        self.authenticate = patch("polskiflow.auth.authenticate_access_token")
        self.user_from_token = self.authenticate.start()
        self.user_from_token.return_value = PL_USER
        self.addCleanup(self.authenticate.stop)

    def signed_in(self):
        self.client.cookies[ACCESS_COOKIE] = "fixture"

    def test_registration_persists_language_even_if_email_confirmation_prevents_session(self):
        response = self.client.get(reverse("register"))
        self.assertContains(response, 'name="study_language"')
        self.assertContains(response, 'value="es"')
        with patch("polskiflow.auth_views.sign_up", return_value=None) as register:
            response = self.client.post(reverse("register"), {
                "email": "new-learner@example.test",
                "password": "SamplePassword875",
                "adult_confirmation": "on",
                "study_language": "es",
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(register.call_args.kwargs["study_language"], "es")
        self.assertIn("next=%2F", register.call_args.kwargs["email_redirect_to"])
        self.assertNotIn("welcome", register.call_args.kwargs["email_redirect_to"])

    def test_switch_updates_account_and_switches_web_surfaces_without_touching_polish(self):
        self.signed_in()
        with patch("polskiflow.auth_views.update_study_language") as update:
            def save(token, code):
                self.user_from_token.return_value = ES_USER if code == "es" else PL_USER
            update.side_effect = save
            result = self.client.post(self.selector, {"study_language": "es"}, follow=True)
            update.assert_called_once_with("fixture", "es")
            self.assertContains(result, "Испанский · A1")
            self.assertNotContains(result, 'href="/history/"')
            self.assertContains(self.client.get(reverse("learn-hub")), reverse("spanish-cafe-pilot"))
            self.assertRedirects(
                self.client.get(reverse("practice-hub")),
                reverse("spanish-cafe-pilot") + "?phase=review",
                fetch_redirect_response=False,
            )
            self.assertRedirects(
                self.client.get(reverse("course")), reverse("learn-hub"), fetch_redirect_response=False,
            )
            self.assertRedirects(self.client.get(reverse("profile")), self.selector, fetch_redirect_response=False)
            self.assertEqual(self.client.post(reverse("profile"), {"level": "A1"}).status_code, 409)

            other_browser = Client()
            other_browser.cookies[ACCESS_COOKIE] = "fixture"
            self.assertContains(other_browser.get(reverse("home")), "Испанский · A1")
            self.assertEqual(other_browser.get(reverse("home")).headers["Content-Language"], "ru")

            result = self.client.post(self.selector, {"study_language": "pl"}, follow=True)
            update.assert_called_with("fixture", "pl")
            self.assertEqual(result.status_code, 200)
            self.assertNotContains(result, "Испанский · A1")
            self.assertEqual(self.client.get(reverse("course")).status_code, 200)

    def test_switch_fails_closed_for_invalid_value_and_failed_write(self):
        self.signed_in()
        with patch("polskiflow.auth_views.update_study_language", side_effect=SupabaseAuthError("offline")) as update:
            self.assertEqual(self.client.post(self.selector, {"study_language": "it"}).status_code, 400)
            update.assert_not_called()
            self.assertEqual(self.client.post(self.selector, {"study_language": "es"}).status_code, 503)
        self.assertNotContains(self.client.get(reverse("home")), "Испанский · A1")

    def test_spanish_practice_shows_empty_review_with_lesson_link(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        url = reverse("spanish-cafe-pilot")
        for language, message, action in (
            ("ru", "В этом браузере пока нет сохранённой фразы.", "Начать урок"),
            ("pl", "W tej przeglądarce nie ma jeszcze zapisanego zwrotu.", "Rozpocznij lekcję"),
            ("en", "There’s no saved phrase in this browser yet.", "Start lesson"),
        ):
            with self.subTest(language=language):
                self.client.cookies["django_language"] = language
                response = self.client.get(reverse("practice-hub"), follow=True)
                self.assertRedirects(response, url + "?phase=review")
                self.assertContains(response, message)
                self.assertContains(response, f'<a class="compact-button" href="{url}">{action}</a>', html=True)
                self.assertNotContains(response, 'name="answer"')

    def test_spanish_practice_opens_saved_review(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        url = reverse("spanish-cafe-pilot")
        self.assertRedirects(self.client.post(url + "?phase=write", {"action": "save"}), url + "?phase=done")
        response = self.client.get(reverse("practice-hub"), follow=True)
        self.assertEqual(response.redirect_chain, [(url + "?phase=review", 302), (url + "?phase=done", 302)])
        self.assertContains(response, "Фраза сохранена")
        self.assertContains(response, '<p lang="es">Un café con leche, por favor.</p>', html=True)

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False)
    def test_disabled_target_falls_back_to_polish_and_is_not_selectable(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        self.assertEqual(self.client.get(reverse("course")).status_code, 200)
        self.assertNotContains(self.client.get(self.selector), 'value="es"')

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=False)
    def test_rollout_flag_keeps_the_existing_web_and_registration(self):
        self.assertNotContains(self.client.get(reverse("register")), 'name="study_language"')
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        self.assertEqual(self.client.get(self.selector).status_code, 404)
        self.assertEqual(self.client.get(reverse("course")).status_code, 200)

    def test_auth_contract_for_signup_and_preference_storage(self):
        with patch("polskiflow.auth._auth_request", return_value={}) as request:
            self.assertIsNone(sign_up("learner@example.test", "password", study_language="es"))
            request.assert_called_once_with("/auth/v1/signup", {
                "email": "learner@example.test", "password": "password",
                "data": {"lingoflow_study_language": "es"},
            })
        with patch("polskiflow.auth._auth_request", return_value={
            "user_metadata": {"lingoflow_study_language": "es"}
        }) as request:
            update_study_language("fixture", "es")
            request.assert_called_once_with(
                "/auth/v1/user", {"data": {"lingoflow_study_language": "es"}},
                method="PUT", access_token="fixture",
            )
