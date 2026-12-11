from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from polskiflow.content_policy import BrowserContentPolicyMiddleware


@override_settings(HOSTED_BROWSER_POLICY_ENABLED=True)
class BrowserContentPolicyTests(SimpleTestCase):
    def test_managed_html_uses_non_enforcing_policy_with_no_external_reporting(self):
        for path in ("/login/", "/sources/", "/exam/b1/"):
            with self.subTest(path=path):
                response = BrowserContentPolicyMiddleware(lambda _: HttpResponse())(
                    RequestFactory().get(path)
                )
                policy = response["Content-Security-Policy-Report-Only"]
                self.assertIn("script-src 'self'", policy)
                self.assertIn("frame-ancestors 'none'", policy)
                self.assertNotIn("report-uri", policy)
                self.assertNotIn("report-to", policy)
                self.assertNotIn("Content-Security-Policy", response)

    def test_media_static_and_api_responses_are_not_touched(self):
        for path, content_type in (
            ("/static/error", "text/html"),
            ("/api/error", "text/html"),
            ("/health/", "application/json"),
            ("/media/clip.mp3", "audio/mpeg"),
        ):
            with self.subTest(path=path):
                response = BrowserContentPolicyMiddleware(
                    lambda _: HttpResponse(content_type=content_type)
                )(RequestFactory().get(path))
                self.assertNotIn("Content-Security-Policy-Report-Only", response)

    @override_settings(HOSTED_BROWSER_POLICY_ENABLED=False)
    def test_local_web_is_not_instrumented(self):
        response = BrowserContentPolicyMiddleware(lambda _: HttpResponse())(
            RequestFactory().get("/")
        )
        self.assertNotIn("Content-Security-Policy-Report-Only", response)
