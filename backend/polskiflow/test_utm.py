from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from polskiflow.auth import SupabaseSession, SupabaseUser
from polskiflow.utm import UTM_COOKIE


class UtmAttributionTests(TestCase):
    def test_landing_with_utm_persists_cookie_and_forwards_to_signup(self):
        landing = self.client.get(
            reverse("login"),
            {"utm_source": "telegram", "utm_medium": "post", "utm_campaign": "dec_launch"},
        )
        self.assertEqual(landing.status_code, 200)
        self.assertIn(UTM_COOKIE, landing.cookies)

        session = SupabaseSession("acc", "ref", 3600, SupabaseUser("u-1", "utm@example.com"))
        with (
            patch("polskiflow.auth_views.consume_auth_attempt", return_value=(True, 0)),
            patch("polskiflow.auth_views.sign_up", return_value=session) as mock_signup,
        ):
            response = self.client.post(
                reverse("register"),
                {"email": "utm@example.com", "password": "StrongPassword123!", "study_language": "pl"},
            )
        self.assertEqual(response.status_code, 302)
        mock_signup.assert_called_once()
        self.assertEqual(
            mock_signup.call_args.kwargs["utm"],
            {"utm_source": "telegram", "utm_medium": "post", "utm_campaign": "dec_launch"},
        )
        self.assertEqual(response.cookies[UTM_COOKIE].value, "")

    def test_invalid_utm_and_forged_cookie_are_ignored(self):
        self.client.cookies[UTM_COOKIE] = "tampered-signature"
        response = self.client.get(
            reverse("login"),
            {"utm_source": "<script>alert(1)</script>", "utm_campaign": "a" * 70},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(UTM_COOKIE, response.cookies)

        session = SupabaseSession("acc", "ref", 3600, SupabaseUser("u-2", "utm2@example.com"))
        with (
            patch("polskiflow.auth_views.consume_auth_attempt", return_value=(True, 0)),
            patch("polskiflow.auth_views.sign_up", return_value=session) as mock_signup,
        ):
            post = self.client.post(
                reverse("register"),
                {"email": "utm2@example.com", "password": "StrongPassword123!", "study_language": "pl"},
            )
        self.assertEqual(post.status_code, 302)
        self.assertNotIn("utm", mock_signup.call_args.kwargs)
