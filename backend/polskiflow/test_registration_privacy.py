from unittest.mock import patch

from django.test import SimpleTestCase


class RegistrationPrivacyTests(SimpleTestCase):
    @patch("polskiflow.auth_views.sign_up", return_value=None)
    @patch("polskiflow.auth_views.consume_auth_attempt", return_value=(True, 0))
    def test_registration_reaches_signup_without_age_declaration(self, rate, signup):
        email = "learner@example.com"
        password = "Bezpieczne2026"
        response = self.client.post("/register/", {"email": email, "password": password})

        self.assertContains(response, "Аккаунт создан. Подтвердите email, затем войдите.")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        rate.assert_called_once()
        signup.assert_called_once()
        self.assertEqual(signup.call_args.args, (email, password))

    def test_form_links_to_privacy_without_age_fields(self):
        response = self.client.get("/register/")

        self.assertNotContains(response, 'name="adult_confirmation"')
        self.assertNotContains(response, 'type="date"')
        self.assertContains(response, 'href="/privacy/"')
