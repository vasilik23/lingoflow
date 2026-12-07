import base64
import gzip
import hashlib
import hmac
import http.client
import io
import json
import socket
import threading
import time
from email.message import Message
from functools import partial
from threading import Barrier
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.request import Request

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, override_settings

from polskiflow import auth, parallel_reads as parallel_reads_mod, progress_store
from polskiflow.auth import (
    HTTPS_CONTEXT,
    SupabaseUser,
    authenticate_access_token,
    delete_account,
    get_request_supabase_user,
    sign_out,
    update_password,
    update_polish_exam_goal,
    update_study_language,
)
from polskiflow.auth_cache import clear_auth_cache_fallback
from polskiflow.parallel_reads import parallel_reads
from polskiflow.progress_store import (
    load_dashboard_progress,
    load_profile_level,
    request_read_scope,
    save_lesson_completion_result,
    save_profile_settings,
)
from polskiflow.supabase_http import (
    DEFAULT_SSL_CONTEXT,
    SupabaseConnectionPool,
    supabase_urlopen,
)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _make_hs256_jwt(payload: dict, secret: str, header: dict | None = None) -> str:
    header_obj = {"alg": "HS256", "typ": "JWT"} if header is None else header
    header_b64 = _b64url(json.dumps(header_obj, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url(sig)}"


class _FakeHTTPResponse:
    def __init__(
        self,
        body: bytes = b"{}",
        *,
        status: int = 200,
        reason: str = "OK",
        headers: dict[str, str] | None = None,
        will_close: bool = False,
    ) -> None:
        self._body = body
        self.status = status
        self.reason = reason
        self.will_close = will_close
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value

    def read(self) -> bytes:
        return self._body


class _FakeSock:
    def __init__(self) -> None:
        self.timeout = None

    def settimeout(self, timeout) -> None:
        self.timeout = timeout


class _FakeConnection:
    def __init__(self, script: list, *, conn_id: int) -> None:
        self._script = script
        self.conn_id = conn_id
        self.sock: _FakeSock | None = _FakeSock()
        self.timeout = None
        self.requests: list[tuple[str, str, bytes | None, dict[str, str]]] = []
        self.closed = False

    def request(self, method, target, body=None, headers=None) -> None:
        self.requests.append((method, target, body, dict(headers or {})))
        step = self._script.pop(0)
        if isinstance(step, Exception):
            raise step
        self._next_response = step

    def getresponse(self):
        step = self._next_response
        if isinstance(step, Exception):
            raise step
        return step

    def close(self) -> None:
        self.closed = True
        self.sock = None


class _ResponseBytes(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class SupabaseHttpPoolTests(SimpleTestCase):
    def test_auth_and_rest_share_default_ssl_context(self):
        self.assertIs(HTTPS_CONTEXT, DEFAULT_SSL_CONTEXT)

    def test_keep_alive_connection_is_reused_across_requests(self):
        created: list[_FakeConnection] = []

        def factory(_scheme, _host, _port, _timeout, _ctx):
            conn = _FakeConnection(
                [
                    _FakeHTTPResponse(b'{"n":1}'),
                    _FakeHTTPResponse(b'{"n":2}'),
                ],
                conn_id=len(created) + 1,
            )
            created.append(conn)
            return conn

        pool = SupabaseConnectionPool(max_per_origin=4, idle_ttl=30.0, connection_factory=factory)
        try:
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/profiles"), timeout=2) as first:
                self.assertEqual(json.load(first), {"n": 1})
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/lesson_completions"), timeout=3) as second:
                self.assertEqual(json.load(second), {"n": 2})

            self.assertEqual(len(created), 1)
            self.assertEqual(len(created[0].requests), 2)
            self.assertEqual(created[0].requests[0][3]["Connection"], "keep-alive")
            self.assertEqual(created[0].sock.timeout, 3)
            self.assertEqual(pool.pool_size(), 1)
        finally:
            pool.close_all()

    def test_automatic_single_retry_on_stale_keep_alive_remote_disconnected(self):
        created: list[_FakeConnection] = []

        def factory(_scheme, _host, _port, _timeout, _ctx):
            if not created:
                conn = _FakeConnection(
                    [
                        _FakeHTTPResponse(b'{"ok":1}'),
                        http.client.RemoteDisconnected("Remote end closed connection"),
                    ],
                    conn_id=1,
                )
            else:
                conn = _FakeConnection(
                    [_FakeHTTPResponse(b'{"ok":2}')],
                    conn_id=2,
                )
            created.append(conn)
            return conn

        pool = SupabaseConnectionPool(connection_factory=factory)
        try:
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/profiles"), timeout=2) as r1:
                self.assertEqual(json.load(r1), {"ok": 1})
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/profiles"), timeout=2) as r2:
                self.assertEqual(json.load(r2), {"ok": 2})

            self.assertEqual(len(created), 2)
            self.assertTrue(created[0].closed)
            self.assertFalse(created[1].closed)
        finally:
            pool.close_all()

    def test_non_idempotent_post_does_not_retry_after_write_error(self):
        created: list[_FakeConnection] = []

        def factory(_scheme, _host, _port, _timeout, _ctx):
            if not created:
                conn = _FakeConnection(
                    [
                        _FakeHTTPResponse(b'{"ok":1}'),
                        http.client.RemoteDisconnected("closed after send"),
                    ],
                    conn_id=1,
                )
            else:
                conn = _FakeConnection([_FakeHTTPResponse(b'{"ok":2}')], conn_id=2)
            created.append(conn)
            return conn

        pool = SupabaseConnectionPool(connection_factory=factory)
        try:
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/profiles"), timeout=2):
                pass
            post_req = Request(
                "https://example.supabase.co/rest/v1/rpc/record_lesson_result",
                data=b"{}",
                method="POST",
            )
            with self.assertRaises(URLError):
                pool.urlopen(post_req, timeout=2)
            self.assertEqual(len(created), 1)
            self.assertTrue(created[0].closed)
        finally:
            pool.close_all()

    def test_gzip_response_and_http_error_and_network_error_translation(self):
        gz_payload = gzip.compress(b'[{"id":"w1"}]')
        gz_error = gzip.compress(b'{"msg":"Invalid token"}')
        script = [
            _FakeHTTPResponse(gz_payload, status=200, headers={"Content-Encoding": "gzip"}),
            _FakeHTTPResponse(gz_error, status=401, reason="Unauthorized", headers={"Content-Encoding": "gzip"}),
            ConnectionRefusedError("refused"),
            TimeoutError("timed out"),
        ]

        def factory(_scheme, _host, _port, _timeout, _ctx):
            return _FakeConnection(script, conn_id=1)

        pool = SupabaseConnectionPool(connection_factory=factory)
        try:
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/personal_words"), timeout=2) as res:
                self.assertEqual(res.status, 200)
                self.assertEqual(json.load(res), [{"id": "w1"}])
                self.assertIsNone(res.headers.get("Content-Encoding"))

            with self.assertRaises(HTTPError) as http_ctx:
                pool.urlopen(Request("https://example.supabase.co/auth/v1/user"), timeout=2)
            self.assertEqual(http_ctx.exception.code, 401)
            self.assertEqual(json.load(http_ctx.exception), {"msg": "Invalid token"})

            with self.assertRaises(URLError):
                pool.urlopen(Request("https://example.supabase.co/auth/v1/user"), timeout=2)

            with self.assertRaises(TimeoutError):
                pool.urlopen(Request("https://example.supabase.co/auth/v1/user"), timeout=2)
        finally:
            pool.close_all()

    def test_respects_urllib_request_urlopen_monkeypatch(self):
        fake = MagicMock(return_value=_ResponseBytes(b'[{"level":"B1"}]'))
        with patch("urllib.request.urlopen", fake):
            req = Request("https://example.supabase.co/rest/v1/profiles")
            with supabase_urlopen(req, timeout=2, context=DEFAULT_SSL_CONTEXT) as response:
                self.assertEqual(json.load(response), [{"level": "B1"}])
        fake.assert_called_once_with(req, timeout=2, context=DEFAULT_SSL_CONTEXT)

    def test_peer_closed_socket_is_reopened_before_writing_post(self):
        client_sock, peer_sock = socket.socketpair()
        self.addCleanup(client_sock.close)
        self.addCleanup(peer_sock.close)
        created: list[_FakeConnection] = []

        def factory(_scheme, _host, _port, _timeout, _ctx):
            conn = _FakeConnection([_FakeHTTPResponse(b'{"ok":true}')], conn_id=len(created) + 1)
            if not created:
                conn.sock = client_sock
            created.append(conn)
            return conn

        pool = SupabaseConnectionPool(connection_factory=factory)
        try:
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/profiles"), timeout=2):
                pass
            # Peer closes idle keep-alive socket before our POST is written.
            peer_sock.close()
            post_req = Request(
                "https://example.supabase.co/rest/v1/rpc/record_lesson_result",
                data=b'{"x":1}',
                method="POST",
            )
            with pool.urlopen(post_req, timeout=2) as response:
                self.assertEqual(json.load(response), {"ok": True})
            self.assertEqual(len(created), 2)
            self.assertTrue(created[0].closed)
            self.assertEqual(len(created[0].requests), 1)
            self.assertEqual(len(created[1].requests), 1)
            self.assertEqual(created[1].requests[0][0], "POST")
        finally:
            pool.close_all()

    def test_idle_ttl_expiration_and_max_per_origin_eviction(self):
        created: list[_FakeConnection] = []

        def factory(_scheme, _host, _port, _timeout, _ctx):
            conn = _FakeConnection([_FakeHTTPResponse(b"{}")], conn_id=len(created) + 1)
            created.append(conn)
            return conn

        pool = SupabaseConnectionPool(max_per_origin=1, idle_ttl=0.0, connection_factory=factory)
        try:
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/a"), timeout=2):
                pass
            time.sleep(0.005)
            with pool.urlopen(Request("https://example.supabase.co/rest/v1/b"), timeout=2):
                pass
            self.assertEqual(len(created), 2)
            self.assertTrue(created[0].closed)
        finally:
            pool.close_all()


@override_settings(
    SUPABASE_URL="https://project.supabase.co",
    SUPABASE_ANON_KEY="public-anon-key",
    SUPABASE_JWT_SECRET="super-secret-hs256-key-2026",
    SUPABASE_AUTH_USER_CACHE_TTL=60,
    SUPABASE_AUTH_TIMEOUT=2,
)
class LocalJwtAndAuthCacheTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        clear_auth_cache_fallback()
        self.addCleanup(cache.clear)
        self.addCleanup(clear_auth_cache_fallback)

    def _valid_claims(self, **overrides) -> dict:
        now = int(time.time())
        claims = {
            "sub": "user-jwt-123",
            "email": "jwt@example.com",
            "aud": "authenticated",
            "iss": "https://project.supabase.co/auth/v1",
            "iat": now - 10,
            "nbf": now - 5,
            "exp": now + 300,
            "user_metadata": {
                "lingoflow_study_language": "es",
                "lingoflow_polish_exam_goal": True,
            },
        }
        claims.update(overrides)
        return claims

    @patch("polskiflow.auth.urlopen")
    def test_valid_hs256_jwt_verifies_locally_without_network(self, mocked_urlopen):
        token = _make_hs256_jwt(self._valid_claims(), "super-secret-hs256-key-2026")
        user = authenticate_access_token(token)
        self.assertEqual(
            user,
            SupabaseUser(
                id="user-jwt-123",
                email="jwt@example.com",
                study_language="es",
                polish_exam_goal=True,
            ),
        )
        mocked_urlopen.assert_not_called()

    @patch("polskiflow.auth.urlopen")
    def test_hs256_rejects_expired_tampered_and_invalid_claims(self, mocked_urlopen):
        secret = "super-secret-hs256-key-2026"
        now = int(time.time())
        invalid_tokens = [
            _make_hs256_jwt(self._valid_claims(exp=now - 1), secret),
            _make_hs256_jwt(self._valid_claims(nbf=now + 60), secret),
            _make_hs256_jwt(self._valid_claims(), "wrong-secret"),
            _make_hs256_jwt(self._valid_claims(), secret, header={"alg": "none", "typ": "JWT"}),
            _make_hs256_jwt(self._valid_claims(), secret, header={"alg": "RS256", "typ": "JWT"}),
            _make_hs256_jwt(self._valid_claims(aud="anon"), secret),
            _make_hs256_jwt(self._valid_claims(iss="https://evil.supabase.co/auth/v1"), secret),
            _make_hs256_jwt(self._valid_claims(sub=""), secret),
            "not-a-jwt",
            "a.b",
        ]
        for bad_token in invalid_tokens:
            with self.subTest(token=bad_token[:24]):
                self.assertIsNone(authenticate_access_token(bad_token))
        mocked_urlopen.assert_not_called()

    @override_settings(SUPABASE_JWT_SECRET="")
    @patch("polskiflow.auth.urlopen")
    def test_fallback_without_secret_uses_auth_cache_and_keep_alive(self, mocked_urlopen):
        mocked_urlopen.return_value = _ResponseBytes(
            json.dumps({"id": "user-remote", "email": "remote@example.com"}).encode()
        )
        first = authenticate_access_token("remote-opaque-token")
        second = authenticate_access_token("remote-opaque-token")
        self.assertEqual(first, SupabaseUser("user-remote", "remote@example.com"))
        self.assertEqual(second, first)
        mocked_urlopen.assert_called_once()

    @patch("polskiflow.auth.urlopen")
    def test_logout_password_change_and_delete_immediately_invalidate_token(self, mocked_urlopen):
        secret = "super-secret-hs256-key-2026"

        logout_token = _make_hs256_jwt(self._valid_claims(sub="u-logout"), secret)
        self.assertIsNotNone(authenticate_access_token(logout_token))
        resp_204 = _ResponseBytes(b"")
        resp_204.status = 204
        mocked_urlopen.return_value = resp_204
        sign_out(logout_token)
        self.assertIsNone(authenticate_access_token(logout_token))

        pw_token = _make_hs256_jwt(self._valid_claims(sub="u-pw"), secret)
        self.assertIsNotNone(authenticate_access_token(pw_token))
        mocked_urlopen.return_value = _ResponseBytes(b"{}")
        update_password(pw_token, "NewStrongPass2026!")
        self.assertIsNone(authenticate_access_token(pw_token))

        del_token = _make_hs256_jwt(self._valid_claims(sub="u-del"), secret)
        self.assertIsNotNone(authenticate_access_token(del_token))
        mocked_urlopen.return_value = _ResponseBytes(b'{"deleted_user_id":"u-del"}')
        delete_account(del_token, "u-del", "CurrentPass2026!")
        self.assertIsNone(authenticate_access_token(del_token))

    @patch("polskiflow.auth.urlopen")
    def test_metadata_updates_refresh_user_even_when_hs256_enabled(self, mocked_urlopen):
        secret = "super-secret-hs256-key-2026"
        token = _make_hs256_jwt(
            self._valid_claims(
                sub="u-meta",
                user_metadata={
                    "lingoflow_study_language": "pl",
                    "lingoflow_polish_exam_goal": False,
                },
            ),
            secret,
        )
        self.assertEqual(authenticate_access_token(token).study_language, "pl")

        mocked_urlopen.side_effect = [
            _ResponseBytes(b'{"user_metadata":{"lingoflow_study_language":"es"}}'),
            _ResponseBytes(
                b'{"id":"u-meta","email":"jwt@example.com","user_metadata":{"lingoflow_study_language":"es","lingoflow_polish_exam_goal":false}}'
            ),
            _ResponseBytes(b'{"user_metadata":{"lingoflow_polish_exam_goal":true}}'),
            _ResponseBytes(
                b'{"id":"u-meta","email":"jwt@example.com","user_metadata":{"lingoflow_study_language":"es","lingoflow_polish_exam_goal":true}}'
            ),
        ]
        update_study_language(token, "es")
        refreshed = authenticate_access_token(token)
        self.assertEqual(refreshed.study_language, "es")

        update_polish_exam_goal(token, True)
        refreshed_goal = authenticate_access_token(token)
        self.assertTrue(refreshed_goal.polish_exam_goal)

    @patch("polskiflow.auth.authenticate_access_token")
    def test_per_request_memoization_prevents_duplicate_verification(self, mocked_auth):
        mocked_auth.return_value = SupabaseUser("u-req", "req@example.com")
        request = RequestFactory().get("/")
        first = get_request_supabase_user(request, "same-token")
        second = get_request_supabase_user(request, "same-token")
        self.assertEqual(first, second)
        mocked_auth.assert_called_once_with("same-token")


@override_settings(
    SUPABASE_URL="https://project.supabase.co",
    SUPABASE_ANON_KEY="public-key",
    SUPABASE_AUTH_TIMEOUT=2,
)
class ParallelReadsAndProgressCoalescingTests(SimpleTestCase):
    def test_executor_is_reused_and_nested_reads_never_deadlock(self):
        parallel_reads_mod.shutdown_pools()
        self.addCleanup(parallel_reads_mod.shutdown_pools)

        # Single-op fast path should not even spin up a pool.
        self.assertEqual(parallel_reads(lambda: "single"), ("single",))
        self.assertEqual(parallel_reads_mod._POOLS, {})

        # Multi-op reuses depth-0 pool across calls.
        self.assertEqual(parallel_reads(lambda: 1, lambda: 2), (1, 2))
        pool0 = parallel_reads_mod._POOLS[0]
        self.assertEqual(parallel_reads(lambda: 3, lambda: 4), (3, 4))
        self.assertIs(parallel_reads_mod._POOLS[0], pool0)

        # Nested parallel_reads inside a worker operation (operations[1]) must not deadlock.
        nested_barrier = Barrier(2)

        def nested_leaf(val):
            nested_barrier.wait(timeout=2)
            return val

        def worker_calling_nested():
            return parallel_reads(partial(nested_leaf, "x"), partial(nested_leaf, "y"))

        outer = parallel_reads(lambda: "main", worker_calling_nested)
        self.assertEqual(outer, ("main", ("x", "y")))

    def test_concurrent_parallel_reads_are_thread_safe(self):
        results: list[tuple[int, int] | None] = [None] * 6
        errors: list[Exception] = []

        def caller(idx: int):
            try:
                results[idx] = parallel_reads(lambda: idx * 10, lambda: idx * 10 + 1)
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=caller, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)
        self.assertEqual(errors, [])
        self.assertEqual(results, [(i * 10, i * 10 + 1) for i in range(6)])

    @patch("polskiflow.progress_store.urlopen")
    def test_request_read_scope_coalesces_overlapping_reads_and_invalidates_on_write(self, mocked_urlopen):
        def fake_transport(request, **_kwargs):
            if request.get_method() in ("PATCH", "POST"):
                resp = _ResponseBytes(b"")
                resp.status = 204
                return resp
            if "/rest/v1/profiles?" in request.full_url:
                return _ResponseBytes(b'[{"display_name":"Ada","level":"B1","daily_goal_minutes":15}]')
            return _ResponseBytes(b'[{"lesson_id":"words","plan_date":"2026-08-17"}]')

        mocked_urlopen.side_effect = fake_transport

        with request_read_scope():
            first_dash = load_dashboard_progress("tok-a", "user-a", "Ada")
            level = load_profile_level("tok-a", "user-a")
            second_dash = load_dashboard_progress("tok-a", "user-a", "Ada")
            self.assertEqual(first_dash.level, "B1")
            self.assertEqual(level, "B1")
            self.assertEqual(second_dash.level, "B1")
            # Only 2 HTTP calls total (profiles + lesson_completions), not 5!
            self.assertEqual(mocked_urlopen.call_count, 2)

            # Different user/token inside same scope never shares data.
            other_level = load_profile_level("tok-b", "user-b")
            self.assertEqual(other_level, "B1")
            self.assertEqual(mocked_urlopen.call_count, 3)

            # A write immediately invalidates the request scope.
            self.assertTrue(save_profile_settings("tok-a", "user-a", "Ada", "B2"))
            self.assertEqual(mocked_urlopen.call_count, 4)
            self.assertEqual(load_profile_level("tok-a", "user-a"), "B1")
            self.assertEqual(mocked_urlopen.call_count, 5)

            self.assertTrue(save_lesson_completion_result("tok-a", "user-a", "words", 5, 5).saved)
            self.assertEqual(mocked_urlopen.call_count, 6)
            load_dashboard_progress("tok-a", "user-a", "Ada")
            self.assertEqual(mocked_urlopen.call_count, 8)

        # Outside request_read_scope, no cross-request caching happens.
        load_profile_level("tok-a", "user-a")
        self.assertEqual(mocked_urlopen.call_count, 9)

    @patch("polskiflow.progress_store.urlopen")
    def test_concurrent_same_request_reads_coalesce_via_single_flight(self, mocked_urlopen):
        call_lock = threading.Lock()
        calls = 0

        def slow_transport(_request, **_kwargs):
            nonlocal calls
            time.sleep(0.03)
            with call_lock:
                calls += 1
            return _ResponseBytes(b'[{"level":"A2"}]')

        mocked_urlopen.side_effect = slow_transport

        with request_read_scope():
            levels = parallel_reads(
                partial(load_profile_level, "tok-sf", "user-sf"),
                partial(load_profile_level, "tok-sf", "user-sf"),
                partial(load_profile_level, "tok-sf", "user-sf"),
            )
        self.assertEqual(levels, ("A2", "A2", "A2"))
        self.assertEqual(calls, 1)
