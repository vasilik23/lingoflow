"""Tests for local JWKS (ES256/RS256) JWT verification and Today SQL RPC snapshot."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import time
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings

from polskiflow.auth import (
    SupabaseUser,
    authenticate_access_token,
    delete_account,
    sign_out,
    update_password,
    update_polish_exam_goal,
    update_study_language,
)
from polskiflow.auth_cache import clear_auth_cache_fallback
from polskiflow.jwks import (
    _P256_GX,
    _P256_GY,
    _P256_N,
    _P256_P,
    _SHA256_DIGEST_INFO_PREFIX,
    _p256_mul,
    clear_jwks_cache,
)
from polskiflow.today_snapshot_store import (
    clear_today_snapshot_rpc_state,
    load_today_snapshot,
)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _int_to_b64url(value: int, length: int | None = None) -> str:
    if length is None:
        length = max(1, (value.bit_length() + 7) // 8)
    return _b64url(value.to_bytes(length, "big"))


def _make_es256_keypair(private_d: int, kid: str = "es-kid-1") -> tuple[int, dict]:
    """Build a deterministic P-256 JWK from private scalar d (for tests only)."""
    x_jac, y_jac, z_jac = _p256_mul(private_d, _P256_GX, _P256_GY)
    z_inv = pow(z_jac, -1, _P256_P)
    z_inv2 = (z_inv * z_inv) % _P256_P
    qx = (x_jac * z_inv2) % _P256_P
    qy = (y_jac * z_inv2 * z_inv) % _P256_P
    jwk = {
        "kty": "EC",
        "crv": "P-256",
        "use": "sig",
        "alg": "ES256",
        "kid": kid,
        "x": _int_to_b64url(qx, 32),
        "y": _int_to_b64url(qy, 32),
    }
    return private_d, jwk


def _sign_es256_jwt(claims: dict, private_d: int, *, kid: str = "es-kid-1", k_nonce: int = 0x123456789ABCDEF) -> str:
    header = {"alg": "ES256", "typ": "JWT", "kid": kid}
    header_b64 = _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")

    z = int.from_bytes(hashlib.sha256(signing_input).digest(), "big")
    rx_jac, _ry_jac, rz_jac = _p256_mul(k_nonce, _P256_GX, _P256_GY)
    rz_inv = pow(rz_jac, -1, _P256_P)
    rx = (rx_jac * rz_inv * rz_inv) % _P256_P
    r = rx % _P256_N
    s = (pow(k_nonce, -1, _P256_N) * (z + r * private_d)) % _P256_N
    sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"{header_b64}.{payload_b64}.{_b64url(sig)}"


def _make_rs256_keypair(kid: str = "rsa-kid-1") -> tuple[int, int, dict]:
    """Build a deterministic 1024-bit RSA keypair (for tests only)."""
    # Two known 512-bit primes (safe for unit test signature round-trips).
    p = (1 << 512) + 111
    while not _is_probable_prime(p):
        p += 2
    q = (1 << 512) + 100003
    while not _is_probable_prime(q):
        q += 2
    n = p * q
    e = 65537
    phi = (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    jwk = {
        "kty": "RSA",
        "use": "sig",
        "alg": "RS256",
        "kid": kid,
        "n": _int_to_b64url(n),
        "e": _int_to_b64url(e),
    }
    return n, d, jwk


def _is_probable_prime(n: int) -> bool:
    if n < 2:
        return False
    for small in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n == small:
            return True
        if n % small == 0:
            return False
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11):
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _sign_rs256_jwt(claims: dict, n: int, d: int, *, kid: str = "rsa-kid-1") -> str:
    header = {"alg": "RS256", "typ": "JWT", "kid": kid}
    header_b64 = _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")

    k = (n.bit_length() + 7) // 8
    t = _SHA256_DIGEST_INFO_PREFIX + hashlib.sha256(signing_input).digest()
    ps_len = k - len(t) - 3
    em = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + t
    sig_int = pow(int.from_bytes(em, "big"), d, n)
    sig = sig_int.to_bytes(k, "big")
    return f"{header_b64}.{payload_b64}.{_b64url(sig)}"


class _JsonResponse(io.BytesIO):
    def __init__(self, payload: object, status: int = 200):
        super().__init__(json.dumps(payload).encode("utf-8"))
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


@override_settings(
    SUPABASE_URL="https://project.supabase.co",
    SUPABASE_ANON_KEY="public-anon-key",
    SUPABASE_JWT_SECRET="",
    SUPABASE_JWKS_ENABLED=True,
    SUPABASE_JWKS_CACHE_TTL=3600,
    SUPABASE_JWKS_TIMEOUT=2,
    SUPABASE_AUTH_USER_CACHE_TTL=60,
    SUPABASE_AUTH_TIMEOUT=2,
)
class JwksVerificationTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.es_priv, cls.es_jwk = _make_es256_keypair(0xCAFEBABE1234567890ABCDEF, kid="es-1")
        cls.es_priv_2, cls.es_jwk_2 = _make_es256_keypair(0xDEADBEEF0987654321FEDCBA, kid="es-2")
        cls.rsa_n, cls.rsa_d, cls.rsa_jwk = _make_rs256_keypair(kid="rsa-1")

    def setUp(self):
        cache.clear()
        clear_auth_cache_fallback()
        clear_jwks_cache()
        self.addCleanup(cache.clear)
        self.addCleanup(clear_auth_cache_fallback)
        self.addCleanup(clear_jwks_cache)

    def _claims(self, **overrides) -> dict:
        now = int(time.time())
        data = {
            "sub": "user-jwks-42",
            "email": "jwks@example.com",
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
        data.update(overrides)
        return data

    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.jwks.urlopen")
    def test_es256_jwt_verifies_locally_and_caches_jwks(self, jwks_urlopen, auth_urlopen):
        jwks_urlopen.return_value = _JsonResponse({"keys": [self.es_jwk]})
        token1 = _sign_es256_jwt(self._claims(sub="u-1"), self.es_priv, kid="es-1")
        token2 = _sign_es256_jwt(self._claims(sub="u-2"), self.es_priv, kid="es-1")

        user1 = authenticate_access_token(token1)
        user2 = authenticate_access_token(token2)

        self.assertEqual(
            user1,
            SupabaseUser("u-1", "jwks@example.com", study_language="es", polish_exam_goal=True),
        )
        self.assertEqual(user2.id, "u-2")
        jwks_urlopen.assert_called_once()
        auth_urlopen.assert_not_called()

    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.jwks.urlopen")
    def test_rs256_jwt_verifies_locally_without_auth_endpoint(self, jwks_urlopen, auth_urlopen):
        jwks_urlopen.return_value = _JsonResponse({"keys": [self.rsa_jwk]})
        token = _sign_rs256_jwt(self._claims(sub="u-rsa"), self.rsa_n, self.rsa_d, kid="rsa-1")

        user = authenticate_access_token(token)
        self.assertEqual(user.id, "u-rsa")
        jwks_urlopen.assert_called_once()
        auth_urlopen.assert_not_called()

    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.jwks.urlopen")
    def test_invalid_signature_and_bad_claims_rejected_without_fallback(self, jwks_urlopen, auth_urlopen):
        jwks_urlopen.return_value = _JsonResponse({"keys": [self.es_jwk, self.rsa_jwk]})
        now = int(time.time())

        valid_es = _sign_es256_jwt(self._claims(), self.es_priv, kid="es-1")
        h, p, s = valid_es.split(".")
        tampered_payload = _b64url(json.dumps(self._claims(sub="attacker")).encode("utf-8"))
        tampered_es = f"{h}.{tampered_payload}.{s}"

        none_header = _b64url(json.dumps({"alg": "none", "typ": "JWT"}).encode("utf-8"))
        bad_tokens = [
            tampered_es,
            _sign_es256_jwt(self._claims(exp=now - 10), self.es_priv, kid="es-1"),
            _sign_es256_jwt(self._claims(nbf=now + 60), self.es_priv, kid="es-1"),
            _sign_es256_jwt(self._claims(aud="anon"), self.es_priv, kid="es-1"),
            _sign_es256_jwt(self._claims(iss="https://evil.supabase.co/auth/v1"), self.es_priv, kid="es-1"),
            _sign_es256_jwt(self._claims(sub=""), self.es_priv, kid="es-1"),
            f"{none_header}.{p}.{s}",
        ]
        for bad in bad_tokens:
            self.assertIsNone(authenticate_access_token(bad))
        auth_urlopen.assert_not_called()

    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.jwks.urlopen")
    def test_jwks_fetch_failure_falls_back_safely_to_auth_user_endpoint(self, jwks_urlopen, auth_urlopen):
        jwks_urlopen.side_effect = URLError("jwks temporarily unavailable")
        auth_urlopen.return_value = _JsonResponse(
            {"id": "user-jwks-42", "email": "jwks@example.com"}
        )
        token = _sign_es256_jwt(self._claims(), self.es_priv, kid="es-1")

        user = authenticate_access_token(token)
        self.assertEqual(user, SupabaseUser("user-jwks-42", "jwks@example.com"))
        auth_urlopen.assert_called_once()

    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.jwks.urlopen")
    def test_jwks_rotation_refreshes_on_new_kid_after_cooldown(self, jwks_urlopen, auth_urlopen):
        jwks_urlopen.side_effect = [
            _JsonResponse({"keys": [self.es_jwk]}),
            _JsonResponse({"keys": [self.es_jwk, self.es_jwk_2]}),
        ]
        token1 = _sign_es256_jwt(self._claims(sub="u-old"), self.es_priv, kid="es-1")
        self.assertEqual(authenticate_access_token(token1).id, "u-old")

        # Simulate cooldown elapsed so key rotation refresh is allowed.
        from polskiflow import jwks as jwks_mod

        with jwks_mod._LOCK:
            jwks_mod._LAST_FETCH_AT["https://project.supabase.co"] = 0.0

        token2 = _sign_es256_jwt(self._claims(sub="u-new"), self.es_priv_2, kid="es-2")
        self.assertEqual(authenticate_access_token(token2).id, "u-new")
        self.assertEqual(jwks_urlopen.call_count, 2)
        auth_urlopen.assert_not_called()

    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.jwks.urlopen")
    def test_sign_out_password_change_and_delete_revoke_jwks_token_immediately(
        self, jwks_urlopen, auth_urlopen
    ):
        jwks_urlopen.return_value = _JsonResponse({"keys": [self.es_jwk]})

        t_out = _sign_es256_jwt(self._claims(sub="u-out"), self.es_priv, kid="es-1")
        self.assertIsNotNone(authenticate_access_token(t_out))
        auth_urlopen.return_value = _JsonResponse({}, status=204)
        sign_out(t_out)
        self.assertIsNone(authenticate_access_token(t_out))

        t_pw = _sign_es256_jwt(self._claims(sub="u-pw"), self.es_priv, kid="es-1")
        self.assertIsNotNone(authenticate_access_token(t_pw))
        auth_urlopen.return_value = _JsonResponse({})
        update_password(t_pw, "NewPass2026!")
        self.assertIsNone(authenticate_access_token(t_pw))

        t_del = _sign_es256_jwt(self._claims(sub="u-del"), self.es_priv, kid="es-1")
        self.assertIsNotNone(authenticate_access_token(t_del))
        auth_urlopen.return_value = _JsonResponse({"deleted_user_id": "u-del"})
        delete_account(t_del, "u-del", "CurrentPass2026!")
        self.assertIsNone(authenticate_access_token(t_del))

    @patch("polskiflow.auth.urlopen")
    @patch("polskiflow.jwks.urlopen")
    def test_metadata_updates_bypass_local_jwks_and_refresh_from_auth_api(
        self, jwks_urlopen, auth_urlopen
    ):
        jwks_urlopen.return_value = _JsonResponse({"keys": [self.es_jwk]})
        token = _sign_es256_jwt(
            self._claims(
                sub="u-meta",
                user_metadata={"lingoflow_study_language": "pl", "lingoflow_polish_exam_goal": False},
            ),
            self.es_priv,
            kid="es-1",
        )
        self.assertEqual(authenticate_access_token(token).study_language, "pl")

        auth_urlopen.side_effect = [
            _JsonResponse({"user_metadata": {"lingoflow_study_language": "es"}}),
            _JsonResponse(
                {
                    "id": "u-meta",
                    "email": "jwks@example.com",
                    "user_metadata": {"lingoflow_study_language": "es", "lingoflow_polish_exam_goal": False},
                }
            ),
            _JsonResponse({"user_metadata": {"lingoflow_polish_exam_goal": True}}),
            _JsonResponse(
                {
                    "id": "u-meta",
                    "email": "jwks@example.com",
                    "user_metadata": {"lingoflow_study_language": "es", "lingoflow_polish_exam_goal": True},
                }
            ),
        ]
        update_study_language(token, "es")
        self.assertEqual(authenticate_access_token(token).study_language, "es")
        update_polish_exam_goal(token, True)
        self.assertTrue(authenticate_access_token(token).polish_exam_goal)


@override_settings(
    SUPABASE_URL="https://project.supabase.co",
    SUPABASE_ANON_KEY="public-anon-key",
    TODAY_SNAPSHOT_RPC_ENABLED=True,
    SUPABASE_AUTH_TIMEOUT=2,
)
class TodaySnapshotRpcTests(TestCase):
    def setUp(self):
        clear_today_snapshot_rpc_state()
        self.addCleanup(clear_today_snapshot_rpc_state)

    @patch("polskiflow.today_snapshot_store.urlopen")
    def test_load_today_snapshot_parses_single_rpc_payload(self, mocked_urlopen):
        mocked_urlopen.return_value = _JsonResponse(
            {
                "profile": {
                    "display_name": "Kasia",
                    "level": "A2",
                    "daily_goal_lessons": 3,
                    "daily_goal_minutes": 10,
                },
                "completions": [
                    {"lesson_id": "a1-greetings", "plan_date": "2026-12-07", "cards_total": 5, "cards_known": 5}
                ],
                "personal_words": [
                    {
                        "id": "w-1",
                        "word": "kawa",
                        "translation": "кофе",
                        "context": "",
                        "source_text_id": None,
                        "created_at": "2026-12-01T10:00:00Z",
                        "ease_factor": 2.5,
                        "interval_days": 1,
                        "repetitions": 1,
                        "next_review_date": "2026-12-07",
                        "last_reviewed_at": None,
                    }
                ],
                "latest_draft": {
                    "lesson_id": "a2-travel",
                    "lesson_kind": "words",
                    "step_index": 2,
                    "score": 1,
                    "updated_at": "2026-12-07T09:00:00Z",
                },
                "mistakes": [
                    {"lesson_id": "a1-greetings", "question_position": 0, "last_wrong_at": "2026-12-06T08:00:00Z"}
                ],
            }
        )
        snapshot = load_today_snapshot("tok-1", "user-1", "fallback")
        self.assertIsNotNone(snapshot)
        self.assertTrue(snapshot.dashboard.available)
        self.assertEqual(snapshot.dashboard.display_name, "Kasia")
        self.assertEqual(snapshot.dashboard.level, "A2")
        self.assertEqual(snapshot.dashboard.daily_goal_minutes, 10)
        self.assertIn("a1-greetings", snapshot.dashboard.all_completed_lesson_ids)
        self.assertEqual(len(snapshot.personal_words), 1)
        self.assertEqual(snapshot.latest_draft["lesson_id"], "a2-travel")
        self.assertEqual(len(snapshot.mistakes), 1)
        mocked_urlopen.assert_called_once()
        req = mocked_urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://project.supabase.co/rest/v1/rpc/learner_today_snapshot")
        self.assertEqual(req.get_method(), "POST")

    @patch("polskiflow.today_snapshot_store.urlopen")
    def test_missing_rpc_404_caches_negative_hint_and_returns_none(self, mocked_urlopen):
        mocked_urlopen.side_effect = HTTPError(
            "https://project.supabase.co/rest/v1/rpc/learner_today_snapshot",
            404,
            "Not Found",
            {},
            io.BytesIO(b'{"code":"PGRST202"}'),
        )
        self.assertIsNone(load_today_snapshot("tok-1", "user-1", "fallback"))
        # Second call skips HTTP while missing-RPC cooldown is active.
        self.assertIsNone(load_today_snapshot("tok-1", "user-1", "fallback"))
        mocked_urlopen.assert_called_once()

    @patch("polskiflow.auth.authenticate_access_token")
    @patch("polskiflow.today_snapshot_store.urlopen")
    @patch("polskiflow.progress_store.urlopen")
    def test_home_view_uses_single_rpc_without_individual_rest_calls(
        self, progress_urlopen, rpc_urlopen, mocked_auth
    ):
        mocked_auth.return_value = SupabaseUser("u-home", "home@example.com")
        rpc_urlopen.return_value = _JsonResponse(
            {
                "profile": {
                    "display_name": "Jan",
                    "level": "A1",
                    "daily_goal_lessons": 4,
                    "daily_goal_minutes": 15,
                },
                "completions": [],
                "personal_words": [],
                "latest_draft": None,
                "mistakes": [],
            }
        )
        response = self.client.get("/", HTTP_AUTHORIZATION="Bearer token-home")
        self.assertEqual(response.status_code, 200)
        rpc_urlopen.assert_called_once()
        progress_urlopen.assert_not_called()

    @patch("polskiflow.auth.authenticate_access_token")
    @patch("polskiflow.today_snapshot_store.urlopen")
    @patch("polskiflow.progress_store.urlopen")
    @patch("polskiflow.dictionary_store.urlopen")
    @patch("polskiflow.lesson_draft_store.urlopen")
    @patch("polskiflow.mistake_store.urlopen")
    def test_home_view_falls_back_to_parallel_reads_when_rpc_404(
        self, mistake_open, draft_open, dict_open, prog_open, rpc_open, mocked_auth
    ):
        mocked_auth.return_value = SupabaseUser("u-fb", "fb@example.com")
        rpc_open.side_effect = HTTPError(
            "https://project.supabase.co/rest/v1/rpc/learner_today_snapshot",
            404,
            "Not Found",
            {},
            io.BytesIO(b"{}"),
        )
        prog_open.side_effect = [
            _JsonResponse([{"display_name": "Fallback", "level": "A1", "daily_goal_lessons": 4, "daily_goal_minutes": 15}]),
            _JsonResponse([]),
        ]
        dict_open.return_value = _JsonResponse([])
        draft_open.return_value = _JsonResponse([])
        mistake_open.return_value = _JsonResponse([])

        response = self.client.get("/", HTTP_AUTHORIZATION="Bearer token-fb")
        self.assertEqual(response.status_code, 200)
        rpc_open.assert_called_once()
        self.assertEqual(prog_open.call_count, 2)
        dict_open.assert_called_once()
        draft_open.assert_called_once()
        mistake_open.assert_called_once()

    def test_today_snapshot_migration_enforces_security_invoker_and_grants(self):
        migration = (
            Path(__file__).resolve().parents[2]
            / "supabase"
            / "migrations"
            / "20261207213000_learner_today_snapshot_rpc.sql"
        )
        sql = migration.read_text(encoding="utf-8").lower()
        self.assertIn("create or replace function public.learner_today_snapshot()", sql)
        self.assertIn("security invoker", sql)
        self.assertIn("set search_path = public", sql)
        self.assertIn("auth.uid()", sql)
        self.assertIn("revoke all on function public.learner_today_snapshot()", sql)
        self.assertIn("grant execute on function public.learner_today_snapshot()", sql)
        self.assertIn("to authenticated", sql)
        self.assertIn("notify pgrst, 'reload schema'", sql)
