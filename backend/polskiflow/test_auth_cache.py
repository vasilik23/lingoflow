from unittest.mock import patch

from django.core.cache import cache
from django.http import HttpResponse
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseAuthError, SupabaseUser
from polskiflow.auth_cache import PrivateWebCacheMiddleware
from polskiflow.progress_store import DashboardProgress


class PrivateWebCacheMiddlewareTests(SimpleTestCase):
    def test_all_statuses_and_canonical_redirects_are_private(self):
        for path in ("/login/", "/register/", "/login", "/register"):
            for status in (200, 302, 403, 405, 429, 500):
                with self.subTest(path=path, status=status):
                    response = HttpResponse(status=status)
                    response["Cache-Control"] = "public, max-age=300"
                    middleware = PrivateWebCacheMiddleware(lambda request: response)
                    result = middleware(RequestFactory().get(path))
                    self.assertEqual(result["Cache-Control"], "private, no-store")
                    self.assertEqual(result["Expires"], "0")

    def test_authenticated_html_replaces_public_and_edge_cache_policies(self):
        for status in (200, 302, 400, 403, 404, 500):
            with self.subTest(status=status):
                def respond(request):
                    request.supabase_user = SupabaseUser("learner-123", None)
                    response = HttpResponse(status=status)
                    for header in ("Cache-Control", "CDN-Cache-Control", "Vercel-CDN-Cache-Control"):
                        response[header] = "public, max-age=300"
                    return response

                response = PrivateWebCacheMiddleware(respond)(RequestFactory().get("/sources/"))
                for header in ("Cache-Control", "CDN-Cache-Control", "Vercel-CDN-Cache-Control"):
                    self.assertEqual(response[header], "private, no-store")

    def test_authenticated_api_static_and_non_html_keep_their_own_policies(self):
        for path, content_type in (
            ("/api/not-found/", "text/html"),
            ("/static/not-found/", "text/html"),
            ("/service-worker.js", "application/javascript"),
            ("/other.json", "application/json"),
        ):
            with self.subTest(path=path):
                request = RequestFactory().get(path)
                request.supabase_user = SupabaseUser("learner-123", None)
                response = HttpResponse(content_type=content_type)
                response["Cache-Control"] = "public, max-age=300"
                result = PrivateWebCacheMiddleware(lambda request: response)(request)
                self.assertEqual(result["Cache-Control"], "public, max-age=300")

    def test_public_response_keeps_its_cache_policy(self):
        response = HttpResponse()
        response["Cache-Control"] = "public, max-age=300"
        result = PrivateWebCacheMiddleware(lambda request: response)(
            RequestFactory().get("/api/v1/catalog/")
        )
        self.assertEqual(result["Cache-Control"], "public, max-age=300")


@override_settings(AUTH_FORM_RATE_LIMITS={"login": (1, 60), "register": (1, 60)})
class AuthCacheViewTests(TestCase):
    def setUp(self):
        cache.clear()

    def assert_private(self, response, status):
        self.assertEqual(response.status_code, status)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response["Pragma"], "no-cache")
        self.assertEqual(response["Expires"], "0")

    def test_forms_validation_method_errors_and_csrf_rejections(self):
        for path in ("/login/", "/register/"):
            with self.subTest(path=path):
                self.assert_private(self.client.get(path), 200)
                self.assert_private(self.client.post(path, {}), 200)
                self.assert_private(self.client.put(path), 405)
                self.assert_private(Client(enforce_csrf_checks=True).post(path, {}), 403)

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_https_redirects_are_private(self):
        for path in ("/login/", "/register/"):
            self.assert_private(self.client.get(path), 301)

    def test_upstream_errors_and_rate_limits(self):
        for path, function in (("/login/", "sign_in"), ("/register/", "sign_up")):
            with self.subTest(path=path), patch(
                f"polskiflow.auth_views.{function}", side_effect=SupabaseAuthError("Ошибка входа")
            ):
                payload = {"email": "learner@example.com", "password": "StrongPassword2026!"}
                self.assert_private(self.client.post(path, payload), 200)
                self.assert_private(self.client.post(path, payload), 429)

    @patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser("user-123", "learner@example.com"))
    def test_authenticated_redirects_are_private(self, _auth):
        self.client.cookies[ACCESS_COOKIE] = "access"
        for path in ("/login/", "/register/"):
            self.assert_private(self.client.get(path), 302)


@override_settings(ACCOUNT_ACTIVITY_ENABLED=False, DEBUG=False)
class PrivateWebCacheViewTests(SimpleTestCase):
    def assert_private(self, response, status):
        self.assertEqual(response.status_code, status)
        self.assertEqual(response["Cache-Control"], "private, no-store")

    @patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
        "learner-123", "learner@example.test"
    ))
    @patch("polskiflow.auth_views.tasks", return_value=[])
    @patch("polskiflow.auth_views.load_b1_mock_attempts", return_value=[])
    @patch("polskiflow.auth_views.load_dashboard_progress", return_value=DashboardProgress(
        "Learner", "B1", 0, frozenset(), True
    ))
    def test_authenticated_exam_sources_and_fallback_are_private(self, _progress, _attempts, _tasks, _auth):
        self.client.cookies[ACCESS_COOKIE] = "synthetic-token"
        self.assert_private(self.client.get("/exam/b1/?results=1"), 200)
        self.assert_private(self.client.get("/sources/"), 200)
        self.assert_private(self.client.head("/sources/"), 200)
        self.assert_private(self.client.get("/not-a-real-web-page/"), 404)

    @patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
        "learner-123", "learner@example.test"
    ))
    @patch("polskiflow.api_views.public_course_catalog", return_value=[])
    def test_public_catalog_is_cacheable_with_a_browser_session(self, _catalog, _auth):
        self.client.cookies[ACCESS_COOKIE] = "synthetic-token"
        catalog = self.client.get("/api/v1/catalog/")
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog["Cache-Control"], "public, max-age=60, s-maxage=300, stale-while-revalidate=600")

    def test_guest_sources_keep_their_existing_cache_behavior(self):
        response = self.client.get("/sources/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Cache-Control", response)
