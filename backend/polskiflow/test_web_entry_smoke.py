from io import BytesIO, StringIO
from unittest.mock import patch
from urllib.parse import urlsplit

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from polskiflow.domain.synthetic_smoke import SmokeFailure
from polskiflow.domain.web_entry_smoke import run_web_entry_smoke


class LocalResponse(BytesIO):
    def __init__(self, content, status=200, **headers):
        super().__init__(content)
        self.status = status
        self.headers = headers


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
)
class WebEntrySmokeTests(TestCase):
    def rendered_route(self, request, **unused):
        self.assertEqual(request.get_method(), "GET")
        self.assertNotIn("Authorization", request.headers)
        self.assertNotIn("Cookie", request.headers)
        path = urlsplit(request.full_url)
        self.assertEqual((path.scheme, path.netloc), ("https", "example.test"))
        response = self.client.get(path.path + ("?" + path.query if path.query else ""))
        return LocalResponse(response.content, response.status_code, **{
            "Content-Type": response["Content-Type"],
            "X-Request-ID": "fixture",
        })

    @patch("polskiflow.domain.web_entry_smoke.urlopen")
    def test_passes_against_rendered_pages_without_sending_forms(self, fetch):
        fetch.side_effect = self.rendered_route
        results = run_web_entry_smoke("https://example.test")
        self.assertEqual([x.name for x in results], [
            "landing", "demo-pl", "demo-en", "demo-es", "demo-it", "register-pl",
            "register-en", "register-es", "register-it-pilot", "forgot-password",
            "login-course-recovery", "recovery-return-to-course",
        ])
        self.assertEqual(fetch.call_count, len(results))

    @patch("polskiflow.domain.web_entry_smoke.urlopen")
    def test_wrong_preselected_course_fails_without_exposing_html(self, fetch):
        def wrong_course(request, **kwargs):
            if "register/?next=%2Fdemo%2Fes%2F" in request.full_url:
                response = self.rendered_route(request, **kwargs)
                return LocalResponse(
                    response.read().replace(b'value="es" selected', b'value="pl" selected') +
                    b"not-for-the-log",
                    **response.headers,
                )
            return self.rendered_route(request, **kwargs)

        fetch.side_effect = wrong_course
        with self.assertRaises(SmokeFailure) as failure:
            run_web_entry_smoke("https://example.test")
        self.assertEqual(str(failure.exception), "register-es: entry form or course marker missing")

    @patch("polskiflow.domain.web_entry_smoke.urlopen")
    def test_recovery_return_without_course_context_fails(self, fetch):
        def lose_context(request, **kwargs):
            response = self.rendered_route(request, **kwargs)
            if "/forgot-password/?" not in request.full_url:
                return response
            return LocalResponse(
                response.read().replace(b'/login/?next=%2Fdemo%2Fes%2F%3Fphase%3Dwrite', b'/login/'),
                **response.headers,
            )

        fetch.side_effect = lose_context
        with self.assertRaisesMessage(SmokeFailure, "recovery-return-to-course: entry form or course marker missing"):
            run_web_entry_smoke("https://example.test")

    @patch("polskiflow.domain.web_entry_smoke.urlopen")
    def test_unrelated_html_success_is_not_a_valid_landing_page(self, fetch):
        fetch.return_value = LocalResponse(b"<h1>Login</h1>", **{
            "Content-Type": "text/html",
            "X-Request-ID": "fixture",
        })
        with self.assertRaisesMessage(SmokeFailure, "landing: entry form or course marker missing"):
            run_web_entry_smoke("https://example.test")

    def test_cannot_enable_with_a_private_token(self):
        with self.assertRaisesMessage(CommandError, "web-entry requires public-only"):
            call_command("production_smoke", "https://example.test", web_entry=True, stdout=StringIO())
