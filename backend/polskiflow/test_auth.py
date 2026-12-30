import io
import json
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit

from django.test import Client, SimpleTestCase, override_settings

from polskiflow.auth import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    SupabaseAuthError,
    SupabaseSession,
    SupabaseUser,
    authenticate_access_token,
    delete_account,
    request_password_reset,
    resend_signup_confirmation,
    sign_in,
    sign_out,
    sign_up,
    update_password,
)


class _Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


@override_settings(
    SUPABASE_URL="https://project.supabase.co",
    SUPABASE_ANON_KEY="public-anon-key",
    SUPABASE_AUTH_TIMEOUT=2,
    SUPABASE_AUTH_NETWORK_ATTEMPTS=3,
    SUPABASE_AUTH_RETRY_BACKOFF=0.01,
)
class SupabaseAuthTests(SimpleTestCase):
    @patch("polskiflow.auth.urlopen")
    def test_sign_out_revokes_only_the_callers_session(self, urlopen):
        response = _Response(b"")
        response.status = 204
        urlopen.return_value = response

        sign_out("user-access")

        urlopen.assert_called_once()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://project.supabase.co/auth/v1/logout?scope=local")
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer user-access")
        self.assertEqual(request.get_header("Apikey"), "public-anon-key")
        self.assertEqual(json.loads(request.data), {})

    @patch("polskiflow.auth.urlopen")
    def test_account_deletion_uses_user_jwt_and_password_only(self, urlopen):
        urlopen.return_value = _Response(b'{"deleted_user_id":"user-123"}')
        delete_account("user-access", "user-123", "CurrentPassword2026")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.method, "POST")
        self.assertTrue(request.full_url.endswith("/functions/v1/delete-account"))
        self.assertEqual(request.get_header("Apikey"), "public-anon-key")
        self.assertEqual(request.get_header("Authorization"), "Bearer user-access")
        self.assertEqual(json.loads(request.data), {"password": "CurrentPassword2026"})

    @patch("polskiflow.auth.urlopen")
    def test_account_deletion_rejects_mismatched_worker_result(self, urlopen):
        urlopen.return_value = _Response(b'{"deleted_user_id":"another-user"}')
        with self.assertRaises(SupabaseAuthError):
            delete_account("user-access", "user-123", "CurrentPassword2026")

    @patch("polskiflow.auth.urlopen")
    def test_password_recovery_uses_allowed_redirect(self, urlopen):
        urlopen.return_value = _Response(b"{}")

        request_password_reset(
            "learner@example.com", "https://polish.example/reset-password/"
        )

        request = urlopen.call_args.args[0]
        self.assertIn("/auth/v1/recover?redirect_to=https://polish.example/reset-password/", request.full_url)
        self.assertEqual(json.loads(request.data), {"email": "learner@example.com"})

    @patch("polskiflow.auth.urlopen")
    def test_signup_confirmation_resend_does_not_create_user(self, urlopen):
        urlopen.return_value = _Response(b"{}")

        resend_signup_confirmation("learner@example.com", "https://polish.example/login/")

        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/auth/v1/resend"))
        self.assertEqual(json.loads(request.data)["type"], "signup")
        self.assertEqual(json.loads(request.data)["options"]["email_redirect_to"], "https://polish.example/login/")

    @patch("polskiflow.auth.urlopen")
    def test_recovery_token_updates_password_with_put(self, urlopen):
        urlopen.return_value = _Response(b"{}")

        update_password("recovery-access", "Bezpieczne2026")

        request = urlopen.call_args.args[0]
        self.assertEqual(request.method, "PUT")
        self.assertTrue(request.full_url.endswith("/auth/v1/user"))
        self.assertEqual(request.get_header("Authorization"), "Bearer recovery-access")
        self.assertEqual(json.loads(request.data), {"password": "Bezpieczne2026"})

    @patch("polskiflow.auth.urlopen")
    def test_authenticated_password_change_sends_current_password(self, urlopen):
        urlopen.return_value = _Response(b"{}")

        update_password("access", "NewPassword2026", current_password="OldPassword2026")

        request = urlopen.call_args.args[0]
        self.assertEqual(request.method, "PUT")
        self.assertEqual(json.loads(request.data), {
            "password": "NewPassword2026",
            "current_password": "OldPassword2026",
        })

    @patch("polskiflow.auth.urlopen")
    def test_valid_token_populates_current_user(self, urlopen):
        urlopen.return_value = _Response(
            json.dumps({"id": "user-123", "email": "learner@example.com"}).encode()
        )

        response = self.client.get(
            "/api/auth/me/", headers={"Authorization": "Bearer access-token"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], "user-123")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer access-token")
        self.assertEqual(request.get_header("Apikey"), "public-anon-key")
        self.assertIn("context", urlopen.call_args.kwargs)

    def test_missing_token_is_rejected(self):
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 401)

    @override_settings(SUPABASE_URL="", SUPABASE_ANON_KEY="")
    def test_authentication_is_disabled_without_configuration(self):
        self.assertIsNone(authenticate_access_token("token"))

    @patch("polskiflow.auth.authenticate_access_token")
    def test_middleware_exposes_verified_user(self, authenticate):
        authenticate.return_value = SupabaseUser("user-456", None)
        response = self.client.get(
            "/api/auth/me/", headers={"Authorization": "Bearer token"}
        )
        self.assertEqual(response.json(), {"id": "user-456", "email": None})

    @patch("polskiflow.auth.urlopen")
    def test_password_sign_in_returns_session(self, urlopen):
        urlopen.return_value = _Response(
            json.dumps(
                {
                    "access_token": "access",
                    "refresh_token": "refresh",
                    "expires_in": 3600,
                    "user": {"id": "user-123", "email": "learner@example.com"},
                }
            ).encode()
        )

        session = sign_in("learner@example.com", "password")

        self.assertEqual(session.access_token, "access")
        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/auth/v1/token?grant_type=password"))
        self.assertEqual(json.loads(request.data), {
            "email": "learner@example.com",
            "password": "password",
        })
        self.assertIn("context", urlopen.call_args.kwargs)

    @patch("polskiflow.auth.urlopen")
    def test_signup_sets_safe_welcome_redirect(self, urlopen):
        urlopen.return_value = _Response(b'{}')
        self.assertIsNone(
            sign_up(
                "learner@example.com",
                "Bezpieczne2026",
                email_redirect_to="https://polish.example/login/?next=%2Fwelcome%2F",
            )
        )
        payload = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(
            payload["options"]["email_redirect_to"],
            "https://polish.example/login/?next=%2Fwelcome%2F",
        )

    @patch("polskiflow.auth.time.sleep")
    @patch("polskiflow.auth.urlopen")
    def test_password_sign_in_retries_one_network_failure(self, urlopen, sleep):
        urlopen.side_effect = [
            URLError("temporary failure"),
            _Response(
                json.dumps(
                    {
                        "access_token": "access",
                        "refresh_token": "refresh",
                        "expires_in": 3600,
                        "user": {"id": "user-123", "email": "learner@example.com"},
                    }
                ).encode()
            ),
        ]

        session = sign_in("learner@example.com", "password")

        self.assertEqual(session.user.id, "user-123")
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(0.01)
        self.assertIsNot(urlopen.call_args_list[0].args[0], urlopen.call_args_list[1].args[0])

    @patch("polskiflow.auth.time.sleep")
    @patch("polskiflow.auth.urlopen", side_effect=URLError("service unavailable"))
    def test_password_sign_in_reports_network_failure_after_retry(self, urlopen, sleep):
        with self.assertRaisesMessage(
            SupabaseAuthError, "Сервис авторизации временно недоступен"
        ):
            sign_in("learner@example.com", "password")

        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0.01, 0.02])

    @patch("polskiflow.auth.refresh_session")
    @patch("polskiflow.auth.authenticate_access_token")
    def test_expired_cookie_session_is_refreshed(self, authenticate, refresh):
        authenticate.return_value = None
        refresh.return_value = SupabaseSession(
            "new-access",
            "new-refresh",
            3600,
            SupabaseUser("user-789", "renewed@example.com"),
        )
        self.client.cookies[ACCESS_COOKIE] = "expired-access"
        self.client.cookies[REFRESH_COOKIE] = "refresh"

        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], "user-789")
        self.assertEqual(response.cookies[ACCESS_COOKIE].value, "new-access")
        self.assertTrue(response.cookies[ACCESS_COOKIE]["httponly"])


@override_settings(AUTH_COOKIE_SECURE=False)
class BrowserAuthTests(SimpleTestCase):
    def test_login_uses_product_shell(self):
        response = self.client.get("/login/")

        self.assertContains(response, "Рады видеть!")
        self.assertContains(response, 'class="auth-panel auth-card"')
        self.assertNotContains(response, 'class="auth-brand"')
        self.assertContains(response, "/static/polskiflow/app.css")
        self.assertContains(response, 'href="/forgot-password/"')

    def test_auth_entry_keeps_context_without_appearance_controls(self):
        lesson_path = "/pilot/es/a1/cafe/?phase=write"
        for path, alternate in (("/login/", "/register/"), ("/register/", "/login/")):
            with self.subTest(path=path):
                response = self.client.get(path, {"next": lesson_path})
                self.assertNotContains(response, "data-theme-select aria-label=")
                self.assertContains(response, 'class="auth-entry-heading"')
                self.assertContains(response, f'name="next" value="{lesson_path}"')
                self.assertContains(response, f'href="{alternate}?next=%2Fpilot%2Fes%2Fa1%2Fcafe%2F%3Fphase%3Dwrite"')
                self.assertNotContains(response, 'name="language"')

    @patch("polskiflow.auth_views.request_password_reset")
    def test_leaving_password_recovery_returns_to_the_original_login_context(self, recover):
        lesson_path = "/pilot/es/a1/cafe/?phase=write"
        query = "?next=%2Fpilot%2Fes%2Fa1%2Fcafe%2F%3Fphase%3Dwrite"
        start = self.client.get("/login/" + query)
        self.assertContains(start, f'href="/forgot-password/{query}"')

        forgot = self.client.get("/forgot-password/" + query)
        self.assertContains(forgot, f'href="/login/{query}"')
        self.assertContains(forgot, f'name="next" value="{lesson_path}"')
        self.assertEqual(forgot["Cache-Control"], "private, no-store")

        submitted = self.client.post(
            "/forgot-password/", {"email": "learner@example.test", "next": lesson_path}
        )
        self.assertContains(submitted, f'href="/login/{query}"')
        recover.assert_called_once_with(
            "learner@example.test", "http://testserver/reset-password/"
        )

    def test_recovery_return_link_discards_an_off_site_destination(self):
        forgot = self.client.get("/forgot-password/", {"next": "https://example.test/"})
        self.assertContains(forgot, 'href="/login/"')
        self.assertNotContains(forgot, "example.test")

    @patch("polskiflow.auth_views.request_password_reset")
    def test_password_recovery_request_is_generic_and_not_cached(self, recover):
        response = self.client.post(
            "/forgot-password/", {"email": "learner@example.com"}
        )

        self.assertContains(response, "Если аккаунт существует")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        recover.assert_called_once_with(
            "learner@example.com", "http://testserver/reset-password/"
        )

    @patch("polskiflow.auth_views.request_password_reset", side_effect=SupabaseAuthError("User not found"))
    def test_password_recovery_does_not_reveal_account_existence(self, _recover):
        response = self.client.post(
            "/forgot-password/", {"email": "unknown@example.com"}
        )
        self.assertContains(response, "Если аккаунт существует")
        self.assertNotContains(response, "User not found")

    def test_mail_provider_failure_has_the_same_user_feedback_and_safe_logs(self):
        for route, operation, provider in (
            ("/forgot-password/", "forgot", "request_password_reset"),
            ("/resend-confirmation/", "resend", "resend_signup_confirmation"),
        ):
            with self.subTest(operation=operation):
                data = {"email": "private-fixture@example.test"}
                with patch(f"polskiflow.auth_views.{provider}"):
                    nominal = self.client.post(route, data)
                with patch(f"polskiflow.auth_views.{provider}", side_effect=SupabaseAuthError(
                    "private-fixture@example.test raw provider detail", status_code=503,
                )), self.assertLogs("polskiflow.auth_mail", level="WARNING") as emitted:
                    failed = self.client.post(route, data)
                self.assertEqual(failed.context["mail_status"], nominal.context["mail_status"])
                self.assertEqual(failed.context["mail_hint"], nominal.context["mail_hint"])
                self.assertEqual(failed["Cache-Control"], "private, no-store")
                self.assertContains(failed, "Проверьте входящие и спам")
                self.assertNotContains(failed, "raw provider detail")
                self.assertEqual(emitted.output, [
                    f"WARNING:polskiflow.auth_mail:auth_mail_request_unconfirmed operation={operation} category=provider_unavailable",
                ])

    @patch("polskiflow.auth_views.sign_up")
    def test_signup_email_provider_limit_gives_localized_next_step(self, signup):
        signup.side_effect = SupabaseAuthError(
            "raw detail", status_code=429, code="over_email_send_rate_limit",
        )
        self.client.cookies["django_language"] = "en"
        response = self.client.post("/register/", {
            "email": "new-learner@example.test", "password": "SamplePassword875",
        })
        self.assertContains(response, "Check your inbox and spam folder")
        self.assertNotContains(response, "raw detail")
        self.assertNotContains(response, 'href="/resend-confirmation/')

    def test_reset_page_extracts_fragment_token_in_browser(self):
        response = self.client.get("/reset-password/")

        self.assertContains(response, 'data-recovery-token')
        self.assertContains(response, 'params.get("type") === "recovery"')
        self.assertContains(response, "history.replaceState")
        self.assertContains(response, 'disabled data-recovery-submit')
        self.assertEqual(response["Cache-Control"], "private, no-store")

    @patch("polskiflow.auth_views.update_password")
    def test_password_reset_validates_and_updates_with_recovery_token(self, update):
        response = self.client.post(
            "/reset-password/",
            {
                "recovery_token": "one-time-token",
                "password": "NoweBezpieczne2026",
                "password_confirmation": "NoweBezpieczne2026",
            },
        )

        update.assert_called_once_with("one-time-token", "NoweBezpieczne2026")
        self.assertRedirects(response, "/login/?password_reset=1", fetch_redirect_response=False)
        self.assertEqual(response["Cache-Control"], "private, no-store")

    @patch("polskiflow.auth_views.request_password_reset")
    @patch("polskiflow.auth_views.update_password")
    def test_password_reset_returns_to_the_course_only_in_the_requesting_browser(self, update, recover):
        destination = "/pilot/es/a1/cafe/?phase=write"
        request = self.client.post("/forgot-password/", {
            "email": "learner@example.test", "next": destination,
        })
        receipt = request.cookies["web_recovery_return"]
        self.assertTrue(receipt["httponly"])
        self.assertEqual(receipt["path"], "/reset-password/")
        recover.assert_called_once_with("learner@example.test", "http://testserver/reset-password/")
        data = {"recovery_token": "fixture", "password": "SamplePassword875",
                "password_confirmation": "SamplePassword875"}
        invalid = self.client.post("/reset-password/", {**data, "password_confirmation": "mismatch"})
        self.assertContains(invalid, 'href="/login/?next=%2Fpilot%2Fes%2Fa1%2Fcafe%2F%3Fphase%3Dwrite"')
        self.assertNotIn("web_recovery_return", invalid.cookies)
        update.assert_not_called()
        completed = self.client.post("/reset-password/", {**data, "next": "https://example.test/"})
        self.assertRedirects(
            completed, "/login/?password_reset=1&next=%2Fpilot%2Fes%2Fa1%2Fcafe%2F%3Fphase%3Dwrite",
            fetch_redirect_response=False,
        )
        self.assertEqual(completed.cookies["web_recovery_return"]["max-age"], 0)
        self.client.cookies["web_recovery_return"] = "tampered"
        self.assertRedirects(
            self.client.post("/reset-password/", data), "/login/?password_reset=1", fetch_redirect_response=False,
        )

    @patch("polskiflow.auth_views.update_password")
    def test_password_reset_rejects_missing_token_and_mismatch(self, update):
        missing = self.client.post(
            "/reset-password/",
            {"password": "NoweBezpieczne2026", "password_confirmation": "NoweBezpieczne2026"},
        )
        mismatch = self.client.post(
            "/reset-password/",
            {"recovery_token": "token", "password": "NoweBezpieczne2026", "password_confirmation": "InneBezpieczne2026"},
        )

        self.assertContains(missing, "недействительна или устарела")
        self.assertContains(mismatch, "Пароли не совпадают")
        self.assertContains(mismatch, 'value="token"')
        update.assert_not_called()

    @patch("polskiflow.auth_views.resend_signup_confirmation")
    def test_confirmation_resend_uses_generic_response(self, resend):
        response = self.client.post(
            "/resend-confirmation/", {"email": "learner@example.com"}
        )

        self.assertContains(response, "Если подтверждение ожидается")
        resend.assert_called_once_with(
            "learner@example.com",
            "http://testserver/login/?next=%2F",
        )

    @patch("polskiflow.auth_views.sign_in")
    def test_login_sets_http_only_cookies_and_redirects(self, login):
        login.return_value = SupabaseSession(
            "access",
            "refresh",
            3600,
            SupabaseUser("user-123", "learner@example.com"),
        )

        response = self.client.post(
            "/login/?next=/lesson/words",
            {"email": "learner@example.com", "password": "password", "next": "/lesson/words"},
        )

        self.assertRedirects(response, "/lesson/words", fetch_redirect_response=False)
        self.assertTrue(response.cookies[ACCESS_COOKIE]["httponly"])
        self.assertEqual(response.cookies[REFRESH_COOKIE]["samesite"], "Lax")

    @patch("polskiflow.auth_views.sign_in")
    def test_login_rejects_external_next_url(self, login):
        login.return_value = SupabaseSession(
            "access", "refresh", 3600, SupabaseUser("user-123", None)
        )

        response = self.client.post(
            "/login/",
            {"email": "a@example.com", "password": "password", "next": "https://evil.example"},
        )

        self.assertRedirects(response, "/", fetch_redirect_response=False)

    @patch("polskiflow.auth_views.sign_in")
    def test_login_displays_safe_auth_error(self, login):
        login.side_effect = SupabaseAuthError("Invalid login credentials")
        response = self.client.post(
            "/login/", {"email": "a@example.com", "password": "wrong-password"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid login credentials")
        self.assertNotContains(response, 'href="/resend-confirmation/')

    @override_settings(SUPABASE_URL="https://project.supabase.co", SUPABASE_ANON_KEY="public-anon-key")
    @patch("polskiflow.auth.urlopen")
    def test_unconfirmed_login_offers_to_resend_with_the_same_destination(self, urlopen):
        urlopen.side_effect = HTTPError(
            "https://project.supabase.co/auth/v1/token", 400, "Bad Request", None,
            io.BytesIO(b'{"code":400,"error_code":"email_not_confirmed","msg":"Email confirmation is required"}'),
        )
        response = self.client.post("/login/?next=/profile/", {
            "email": "learner@example.com", "password": "Bezpieczne2026",
        })
        self.assertContains(response, 'href="/resend-confirmation/?next=%2Fprofile%2F"')
        self.assertContains(response, 'value="learner@example.com"')

    def test_protected_page_redirects_guest_to_login(self):
        response = self.client.get("/course/")
        self.assertRedirects(response, "/login/?next=%2Fcourse%2F", fetch_redirect_response=False)

    @patch("polskiflow.auth_views.sign_up")
    def test_registration_waits_for_email_confirmation(self, signup):
        self.assertNotContains(self.client.get("/register/"), 'href="/resend-confirmation/')
        signup.return_value = None
        response = self.client.post(
            "/register/", {"email": "new@example.com", "password": "Bezpieczne2026"}
        )
        self.assertContains(response, "Подтвердите email")
        self.assertContains(response, 'href="/resend-confirmation/?next=%2Fwelcome%2F"')
        signup.assert_called_once_with(
            "new@example.com",
            "Bezpieczne2026",
            email_redirect_to="http://testserver/login/?next=%2Fwelcome%2F",
        )

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    @patch("polskiflow.auth_views.consume_auth_attempt", return_value=(True, 0))
    @patch("polskiflow.auth_views.sign_up", return_value=None)
    @patch("polskiflow.auth_views.resend_signup_confirmation")
    @patch("polskiflow.auth_views.sign_in")
    def test_first_and_resent_confirmation_return_to_the_same_place(self, login, resend, signup, rate):
        for course, start, target in (
            ("pl", "/", "/welcome/"), ("es", "/", "/"),
            ("es", "/pilot/es/a1/cafe/?phase=write", "/pilot/es/a1/cafe/?phase=write"),
            ("pl", "/pilot/es/a1/cafe/?phase=write", "/welcome/"),
        ):
            with self.subTest(course=course, start=start):
                client = Client()
                email, password = "learner@example.test", "FixturePassword875"
                result = client.post("/register/", {
                    "email": email, "password": password, "study_language": course, "next": start,
                })
                query = urlencode({"next": target})
                resend_route = f"/resend-confirmation/?{query}"
                self.assertContains(result, f'href="{resend_route}"')
                self.assertContains(client.get(resend_route), f'name="next" value="{target}"')
                client.post(resend_route, {"email": email, "next": target})
                first = signup.call_args.kwargs["email_redirect_to"]
                repeated = resend.call_args.args[1]
                self.assertEqual(first, repeated)
                self.assertEqual(urlsplit(repeated).query, query)
                login.return_value = SupabaseSession("access", "refresh", 3600, SupabaseUser(
                    "fixture-owner", email, study_language=course,
                ))
                self.assertRedirects(client.post(f"/login/?{query}", {
                    "email": email, "password": password, "next": target,
                }), target, fetch_redirect_response=False)

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    @patch("polskiflow.auth_views.sign_in")
    def test_legacy_welcome_link_no_longer_sends_spanish_account_to_polish_setup(self, login):
        login.return_value = SupabaseSession("access", "refresh", 3600, SupabaseUser(
            "fixture-owner", "learner@example.test", study_language="es",
        ))
        self.assertRedirects(self.client.post("/login/?next=/welcome/", {
            "email": "learner@example.test", "password": "FixturePassword875",
        }), "/", fetch_redirect_response=False)

    @patch("polskiflow.auth_views.sign_up")
    def test_registration_with_session_opens_onboarding(self, signup):
        signup.return_value = SupabaseSession(
            "access", "refresh", 3600, SupabaseUser("user-123", "new@example.com")
        )
        response = self.client.post(
            "/register/", {"email": "new@example.com", "password": "Bezpieczne2026"}
        )
        self.assertRedirects(response, "/welcome/", fetch_redirect_response=False)
        self.assertTrue(response.cookies[ACCESS_COOKIE]["httponly"])

    @patch("polskiflow.auth_views.sign_up")
    def test_registration_keeps_the_requested_lesson_through_confirmation(self, signup):
        target = "/lesson/review/"
        page = self.client.get("/register/", {"next": target})
        self.assertContains(page, 'name="next" value="/lesson/review/"')
        self.assertContains(page, 'href="/login/?next=%2Flesson%2Freview%2F"')

        data = {"email": "new@example.com", "password": "Bezpieczne2026",
                "next": target}
        signup.return_value = None
        self.assertEqual(self.client.post("/register/", data).status_code, 200)
        self.assertEqual(signup.call_args.kwargs["email_redirect_to"],
                         "http://testserver/login/?next=%2Flesson%2Freview%2F")

        signup.return_value = SupabaseSession(
            "access", "refresh", 3600, SupabaseUser("user-123", "new@example.com")
        )
        self.assertRedirects(self.client.post("/register/", data), target, fetch_redirect_response=False)

    @patch("polskiflow.auth_views.sign_up")
    def test_registration_rejects_weak_password_before_supabase(self, signup):
        response = self.client.post(
            "/register/", {"email": "new@example.com", "password": "Password123"}
        )

        self.assertContains(response, "пароль слишком распространён")
        self.assertContains(response, 'value="new@example.com"')
        signup.assert_not_called()

    def test_registration_explains_free_plan_password_policy(self):
        response = self.client.get("/register/")

        self.assertContains(response, 'minlength="10"')
        self.assertContains(response, 'aria-describedby="password-hint"')
        self.assertContains(response, "строчные и заглавные буквы")

    @patch("polskiflow.auth_views.sign_out")
    @patch("polskiflow.auth.authenticate_access_token")
    def test_logout_clears_auth_cookies(self, authenticate, logout):
        authenticate.return_value = SupabaseUser("user-123", "learner@example.com")
        self.client.cookies[ACCESS_COOKIE] = "access"
        self.client.cookies[REFRESH_COOKIE] = "refresh"

        response = self.client.post("/logout/")

        logout.assert_called_once_with("access")
        self.assertRedirects(response, "/login/", fetch_redirect_response=False)
        self.assertEqual(response.cookies[ACCESS_COOKIE]["max-age"], 0)
        self.assertEqual(response.cookies[REFRESH_COOKIE]["max-age"], 0)

    @override_settings(SUPABASE_URL="https://project.supabase.co", SUPABASE_ANON_KEY="public-anon-key")
    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.auth.authenticate_access_token")
    def test_logout_clears_local_cookies_on_provider_failure_without_global_fallback(self, authenticate, urlopen):
        authenticate.return_value = SupabaseUser("user-123", "learner@example.com")
        self.client.cookies[ACCESS_COOKIE] = "access"
        self.client.cookies[REFRESH_COOKIE] = "refresh"
        urlopen.side_effect = HTTPError("https://project.supabase.co/auth/v1/logout?scope=local", 503,
                                       "unavailable", {}, io.BytesIO(b"{}"))

        response = self.client.post("/logout/")

        self.assertRedirects(response, "/login/", fetch_redirect_response=False)
        self.assertEqual(response.cookies[ACCESS_COOKIE]["max-age"], 0)
        self.assertEqual(response.cookies[REFRESH_COOKIE]["max-age"], 0)
        urlopen.assert_called_once()
        self.assertTrue(urlopen.call_args.args[0].full_url.endswith("/logout?scope=local"))

    @patch("polskiflow.auth_views.sign_out")
    def test_logout_still_requires_post_and_csrf(self, logout):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.get("/logout/").status_code, 405)
        self.assertEqual(client.post("/logout/").status_code, 403)
        logout.assert_not_called()
