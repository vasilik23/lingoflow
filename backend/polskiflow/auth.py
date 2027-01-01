"""Supabase Auth client and request authentication for the Django app."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import time
from dataclasses import dataclass, replace
from functools import wraps
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request

from django.conf import settings
from django.core.signing import BadSignature
from django.http import JsonResponse

from polskiflow.auth_cache import (
    get_cached_user,
    invalidate_cached_user,
    is_metadata_stale,
    is_token_revoked,
    revoke_token,
    set_cached_user,
)
from polskiflow.jwks import verify_jwks_jwt
from polskiflow.spanish_level import SPANISH_LEVEL_METADATA, SPANISH_LEVELS, clear_spanish_level_receipt
from polskiflow.progress_store import request_read_scope
from polskiflow.supabase_http import DEFAULT_SSL_CONTEXT, supabase_urlopen as urlopen

ACCESS_COOKIE = "polskiflow_access_token"
REFRESH_COOKIE = "polskiflow_refresh_token"
REFRESH_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
_STUDY_LANGUAGE_RECEIPT = "lingoflow_study_language_receipt"
_STUDY_LANGUAGE_RECEIPT_SALT = "lingoflow.study-language-v1"
_STUDY_LANGUAGE_RECEIPT_MAX_AGE = 86400
HTTPS_CONTEXT = DEFAULT_SSL_CONTEXT
_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]+$")
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SupabaseUser:
    id: str
    email: str | None
    study_language: str = "pl"
    polish_exam_goal: bool = False
    spanish_level: str = ""


@dataclass(frozen=True)
class SupabaseSession:
    access_token: str
    refresh_token: str
    expires_in: int
    user: SupabaseUser


class SupabaseAuthError(Exception):
    """A safe, user-facing Supabase Auth failure."""

    def __init__(self, message: str, *, status_code: int | None = None, code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class SupabaseAuthMiddleware:
    """Resolve an optional Bearer token through Supabase Auth.

    Token verification stays with Supabase, so Django does not depend on the
    project's current JWT signing algorithm or copy a signing secret.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.supabase_user = None
        request.supabase_access_token = None
        request._supabase_user_cache = {}
        authorization = request.headers.get("Authorization", "")
        scheme, _, token = authorization.partition(" ")
        bearer_token = token if scheme.lower() == "bearer" and token else None
        access_token = bearer_token or request.COOKIES.get(ACCESS_COOKIE)

        if access_token:
            request.supabase_user = get_request_supabase_user(request, access_token)
            if request.supabase_user is not None:
                request.supabase_access_token = access_token

        refreshed_session = None
        clear_cookies = False
        if (
            request.supabase_user is None
            and bearer_token is None
            and request.COOKIES.get(REFRESH_COOKIE)
        ):
            try:
                refreshed_session = refresh_session(request.COOKIES[REFRESH_COOKIE])
            except SupabaseAuthError:
                clear_cookies = True
            else:
                request.supabase_user = refreshed_session.user
                request.supabase_access_token = refreshed_session.access_token
                request._supabase_user_cache[refreshed_session.access_token] = (
                    refreshed_session.user
                )

        if (
            request.supabase_user is not None
            and bearer_token is None
            and refreshed_session is None
            and settings.STUDY_LANGUAGE_SWITCH_ENABLED
            and not request.path_info.startswith("/api/")
        ):
            # A different worker can still verify the old JWT after a profile save.
            # Only the browser's authenticated session gets the confirmed preference.
            request.supabase_user = _apply_study_language_receipt(request)

        from polskiflow.account_activity import record_if_due
        with request_read_scope():
            record_if_due(request)
            response = self.get_response(request)
        if refreshed_session is not None:
            set_auth_cookies(response, refreshed_session)
        elif clear_cookies:
            clear_auth_cookies(response)
        return response


def get_request_supabase_user(request, token: str) -> SupabaseUser | None:
    """Memoize token verification on a single Django request object."""
    if not token:
        return None
    cache_dict = getattr(request, "_supabase_user_cache", None)
    if not isinstance(cache_dict, dict):
        cache_dict = {}
        request._supabase_user_cache = cache_dict
    if token in cache_dict:
        return cache_dict[token]
    user = authenticate_access_token(token)
    cache_dict[token] = user
    return user


def _b64url_decode(segment: str) -> bytes | None:
    if not segment or _B64URL_RE.fullmatch(segment) is None:
        return None
    padded = segment + "=" * (-len(segment) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return None


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _unverified_jwt_exp(token: str) -> float | None:
    """Read JWT exp solely to bound cache TTL after upstream verification."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    payload_bytes = _b64url_decode(parts[1])
    if payload_bytes is None:
        return None
    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    exp = payload.get("exp")
    return float(exp) if _is_number(exp) else None


def _validate_jwt_claims(payload: dict, supabase_url: str) -> SupabaseUser | None:
    now = time.time()
    exp = payload.get("exp")
    if not _is_number(exp) or float(exp) <= now:
        return None
    nbf = payload.get("nbf")
    if nbf is not None and (not _is_number(nbf) or float(nbf) > now):
        return None
    iat = payload.get("iat")
    if iat is not None and not _is_number(iat):
        return None

    aud = payload.get("aud")
    valid_aud = aud == "authenticated" or (
        isinstance(aud, list) and "authenticated" in aud
    )
    if not valid_aud:
        return None

    expected_iss = f"{supabase_url.rstrip('/')}/auth/v1"
    if payload.get("iss") != expected_iss:
        return None

    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        return None

    email = payload.get("email")
    return SupabaseUser(
        id=sub,
        email=email if isinstance(email, str) else None,
        study_language=_study_language_metadata(payload),
        polish_exam_goal=_polish_exam_goal_metadata(payload),
        spanish_level=_spanish_level_metadata(payload),
    )


def _verify_hs256_jwt(
    token: str, secret: str, supabase_url: str
) -> SupabaseUser | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts
    header_bytes = _b64url_decode(header_b64)
    payload_bytes = _b64url_decode(payload_b64)
    sig_bytes = _b64url_decode(sig_b64)
    if header_bytes is None or payload_bytes is None or sig_bytes is None:
        return None
    try:
        header = json.loads(header_bytes.decode("utf-8"))
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(header, dict) or not isinstance(payload, dict):
        return None
    if header.get("alg") != "HS256":
        return None
    typ = header.get("typ")
    if typ is not None and (not isinstance(typ, str) or typ.upper() != "JWT"):
        return None

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        secret.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    if not hmac.compare_digest(sig_bytes, expected_sig):
        return None

    return _validate_jwt_claims(payload, supabase_url)


def _token_remaining_ttl(token: str, default: int = 3600) -> int:
    exp = _unverified_jwt_exp(token)
    if exp is None:
        return default
    return max(1, min(86400, int(exp - time.time()) + 1))


def invalidate_access_token(access_token: str) -> None:
    """Immediately revoke a cached or locally verified access token."""
    if not access_token or not settings.SUPABASE_URL:
        return
    revoke_token(
        settings.SUPABASE_URL,
        settings.SUPABASE_ANON_KEY,
        access_token,
        ttl=_token_remaining_ttl(access_token),
    )


def authenticate_access_token(token: str) -> SupabaseUser | None:
    if not isinstance(token, str) or not token:
        return None
    if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
        return None

    supabase_url = settings.SUPABASE_URL.rstrip("/")
    anon_key = settings.SUPABASE_ANON_KEY
    if is_token_revoked(supabase_url, token):
        return None

    jwt_secret = getattr(settings, "SUPABASE_JWT_SECRET", "")
    metadata_stale = is_metadata_stale(supabase_url, token)
    if jwt_secret and not metadata_stale:
        hs_user = _verify_hs256_jwt(token, jwt_secret, supabase_url)
        if hs_user is not None:
            return hs_user
        # Only try JWKS for asymmetric JWTs (ES256/RS256); never fall through
        # to /auth/v1/user HTTP when local JWT verification is configured.
        if getattr(settings, "SUPABASE_JWKS_ENABLED", True):
            try:
                header_segment = token.split(".", 1)[0]
                header = json.loads(_b64url_decode(header_segment))
                if isinstance(header, dict) and header.get("alg") in {"ES256", "RS256"}:
                    jwks_status, jwks_user = verify_jwks_jwt(
                        token, supabase_url, _validate_jwt_claims
                    )
                    if jwks_status == "verified":
                        return jwks_user
            except (ValueError, TypeError, KeyError):
                pass
        return None

    if not metadata_stale and getattr(settings, "SUPABASE_JWKS_ENABLED", True):
        jwks_status, jwks_user = verify_jwks_jwt(
            token, supabase_url, _validate_jwt_claims
        )
        if jwks_status == "verified":
            return jwks_user
        if jwks_status == "invalid":
            return None

    cache_ttl = int(getattr(settings, "SUPABASE_AUTH_USER_CACHE_TTL", 0))
    cached = get_cached_user(supabase_url, anon_key, token, ttl=cache_ttl)
    if cached is not None:
        return cached

    request = Request(
        f"{supabase_url}/auth/v1/user",
        headers={
            "apikey": anon_key,
            "Authorization": f"Bearer {token}",
        },
    )
    try:
        with urlopen(
            request,
            timeout=settings.SUPABASE_AUTH_TIMEOUT,
            context=HTTPS_CONTEXT,
        ) as response:
            payload = json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return None

    user_id = payload.get("id")
    if not isinstance(user_id, str):
        return None
    email = payload.get("email")
    user = SupabaseUser(
        id=user_id,
        email=email if isinstance(email, str) else None,
        study_language=_study_language_metadata(payload),
        polish_exam_goal=_polish_exam_goal_metadata(payload),
        spanish_level=_spanish_level_metadata(payload),
    )
    set_cached_user(
        supabase_url,
        anon_key,
        token,
        user,
        ttl=cache_ttl,
        token_exp=_unverified_jwt_exp(token),
    )
    return user


def _study_language_metadata(payload: dict) -> str:
    metadata = payload.get("user_metadata")
    value = metadata.get("lingoflow_study_language") if isinstance(metadata, dict) else None
    return value if isinstance(value, str) else "pl"


def _spanish_level_metadata(payload: dict) -> str:
    metadata = payload.get("user_metadata")
    value = metadata.get(SPANISH_LEVEL_METADATA) if isinstance(metadata, dict) else None
    return value if value in SPANISH_LEVELS else ""


def update_spanish_level(access_token: str, level: str) -> None:
    if level not in ("", *SPANISH_LEVELS):
        raise ValueError("Invalid Spanish course level")
    payload = _auth_request(
        "/auth/v1/user", {"data": {SPANISH_LEVEL_METADATA: level}},
        access_token=access_token, method="PUT",
    )
    metadata = payload.get("user_metadata")
    if not isinstance(metadata, dict) or metadata.get(SPANISH_LEVEL_METADATA) != level:
        raise SupabaseAuthError("Spanish level was not saved")
    invalidate_cached_user(
        settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY, access_token,
        mark_metadata_stale=True, ttl=_token_remaining_ttl(access_token),
    )


def _polish_exam_goal_metadata(payload: dict) -> bool:
    metadata = payload.get("user_metadata")
    return isinstance(metadata, dict) and metadata.get("lingoflow_polish_exam_goal") is True


def update_polish_exam_goal(access_token: str, enabled: bool) -> None:
    payload = _auth_request(
        "/auth/v1/user",
        {"data": {"lingoflow_polish_exam_goal": enabled}},
        access_token=access_token,
        method="PUT",
    )
    metadata = payload.get("user_metadata")
    if not isinstance(metadata, dict) or metadata.get("lingoflow_polish_exam_goal") is not enabled:
        raise SupabaseAuthError("Polish exam goal was not saved")
    invalidate_cached_user(
        settings.SUPABASE_URL,
        settings.SUPABASE_ANON_KEY,
        access_token,
        mark_metadata_stale=True,
        ttl=_token_remaining_ttl(access_token),
    )


def update_study_language(access_token: str, language: str) -> None:
    """Persist a display preference, never an authorization claim."""
    payload = _auth_request(
        "/auth/v1/user",
        {"data": {"lingoflow_study_language": language}},
        access_token=access_token,
        method="PUT",
    )
    metadata = payload.get("user_metadata")
    if not isinstance(metadata, dict) or metadata.get("lingoflow_study_language") != language:
        raise SupabaseAuthError("Study language was not saved")
    invalidate_cached_user(
        settings.SUPABASE_URL,
        settings.SUPABASE_ANON_KEY,
        access_token,
        mark_metadata_stale=True,
        ttl=_token_remaining_ttl(access_token),
    )


def sign_in(email: str, password: str) -> SupabaseSession:
    payload = _auth_request(
        "/auth/v1/token?grant_type=password",
        {"email": email, "password": password},
    )
    return _parse_session(payload)


def sign_up(
    email: str, password: str, *, email_redirect_to: str | None = None,
    study_language: str | None = None,
    utm: dict[str, str] | None = None,
) -> SupabaseSession | None:
    signup_payload: dict[str, object] = {"email": email, "password": password}
    user_data: dict[str, object] = {}
    if study_language is not None:
        user_data["lingoflow_study_language"] = study_language
    if utm:
        user_data["lingoflow_utm"] = utm
    if user_data:
        signup_payload["data"] = user_data
    if email_redirect_to:
        signup_payload["options"] = {"email_redirect_to": email_redirect_to}
    payload = _auth_request("/auth/v1/signup", signup_payload)
    if not payload.get("access_token"):
        return None
    return _parse_session(payload)


def request_password_reset(email: str, redirect_to: str) -> None:
    """Send Supabase's one-time password recovery link."""

    _auth_request(
        f"/auth/v1/recover?redirect_to={quote(redirect_to, safe=':/')}",
        {"email": email},
    )


def resend_signup_confirmation(email: str, redirect_to: str) -> None:
    """Resend an existing signup confirmation without creating a new user."""

    _auth_request(
        "/auth/v1/resend",
        {
            "type": "signup",
            "email": email,
            "options": {"email_redirect_to": redirect_to},
        },
    )


def update_password(
    access_token: str, password: str, *, current_password: str | None = None
) -> None:
    """Replace a password for a recovery or authenticated user session."""

    payload = {"password": password}
    if current_password is not None:
        payload["current_password"] = current_password
    _auth_request(
        "/auth/v1/user",
        payload,
        access_token=access_token,
        method="PUT",
    )
    invalidate_access_token(access_token)


def refresh_session(refresh_token: str) -> SupabaseSession:
    payload = _auth_request(
        "/auth/v1/token?grant_type=refresh_token",
        {"refresh_token": refresh_token},
    )
    return _parse_session(payload)


def sign_out(access_token: str) -> None:
    """End this browser session without revoking the user's other sessions."""
    try:
        _auth_request("/auth/v1/logout?scope=local", {}, access_token=access_token)
    finally:
        invalidate_access_token(access_token)


def delete_account(access_token: str, user_id: str, password: str) -> None:
    """Ask the JWT-protected Supabase worker to reauthenticate and delete its caller."""

    payload = _auth_request(
        "/functions/v1/delete-account",
        {"password": password},
        access_token=access_token,
    )
    if payload.get("deleted_user_id") != user_id:
        raise SupabaseAuthError("Не удалось подтвердить удаление аккаунта")
    invalidate_access_token(access_token)


def set_auth_cookies(response, session: SupabaseSession) -> None:
    cookie_options = {
        "httponly": True,
        "secure": settings.AUTH_COOKIE_SECURE,
        "samesite": "Lax",
        "path": "/",
    }
    response.set_cookie(
        ACCESS_COOKIE,
        session.access_token,
        max_age=session.expires_in,
        **cookie_options,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        session.refresh_token,
        max_age=REFRESH_COOKIE_MAX_AGE,
        **cookie_options,
    )


def _study_language_session_key(user: SupabaseUser, access_token: str) -> str:
    return hashlib.sha256(f"{user.id}\0{access_token}".encode()).hexdigest()


def set_study_language_receipt(response, request, language: str) -> None:
    token = request.supabase_access_token
    if not token:
        return
    key = _study_language_session_key(request.supabase_user, token)
    response.set_signed_cookie(
        _STUDY_LANGUAGE_RECEIPT, f"{key}:{language}",
        salt=_STUDY_LANGUAGE_RECEIPT_SALT,
        max_age=_token_remaining_ttl(token),
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True, samesite="Lax", path="/",
    )


def _apply_study_language_receipt(request) -> SupabaseUser:
    user = request.supabase_user
    try:
        receipt = request.get_signed_cookie(
            _STUDY_LANGUAGE_RECEIPT, salt=_STUDY_LANGUAGE_RECEIPT_SALT,
            max_age=_STUDY_LANGUAGE_RECEIPT_MAX_AGE, default="",
        )
    except BadSignature:
        return user
    key, _, language = receipt.partition(":")
    if not language or key != _study_language_session_key(user, request.supabase_access_token):
        return user

    from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_allowed
    from polskiflow.study_mode import available_codes

    allowed = language in available_codes() or (language == ITALIAN_PILOT_ID and italian_pilot_allowed(user))
    return replace(user, study_language=language) if allowed else user


def clear_auth_cookies(response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/", samesite="Lax")
    response.delete_cookie(REFRESH_COOKIE, path="/", samesite="Lax")
    clear_spanish_level_receipt(response)
    response.delete_cookie(_STUDY_LANGUAGE_RECEIPT, path="/", samesite="Lax")


def _auth_request(
    path: str,
    payload: dict[str, object],
    access_token: str | None = None,
    method: str = "POST",
) -> dict:
    if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
        raise SupabaseAuthError("Supabase не настроен")

    body = json.dumps(payload).encode()
    headers = {
        "apikey": settings.SUPABASE_ANON_KEY,
        "Content-Type": "application/json",
    }
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    attempts = max(1, settings.SUPABASE_AUTH_NETWORK_ATTEMPTS)
    for attempt in range(attempts):
        request = Request(
            f"{settings.SUPABASE_URL.rstrip('/')}{path}",
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(
                request,
                timeout=settings.SUPABASE_AUTH_TIMEOUT,
                context=HTTPS_CONTEXT,
            ) as response:
                if response.status == 204:
                    return {}
                result = json.load(response)
        except HTTPError as error:
            raise _http_auth_error(error) from error
        except json.JSONDecodeError as error:
            raise SupabaseAuthError("Сервис авторизации вернул некорректный ответ") from error
        except (URLError, TimeoutError) as error:
            logger.warning(
                "Supabase Auth network request failed (attempt %s/%s, reason=%s)",
                attempt + 1,
                attempts,
                type(getattr(error, "reason", error)).__name__,
            )
            if attempt + 1 == attempts:
                raise SupabaseAuthError(
                    "Сервис авторизации временно недоступен"
                ) from error
            time.sleep(settings.SUPABASE_AUTH_RETRY_BACKOFF * (2**attempt))
            continue
        break
    if not isinstance(result, dict):
        raise SupabaseAuthError("Некорректный ответ сервиса авторизации")
    return result




def _http_auth_error(error: HTTPError) -> SupabaseAuthError:
    try:
        payload = json.load(error)
    except (json.JSONDecodeError, AttributeError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    message = payload.get("msg") or payload.get("message") or payload.get("error_description")
    code = payload.get("error_code") or payload.get("code")
    return SupabaseAuthError(
        message if isinstance(message, str) else "Не удалось выполнить авторизацию",
        status_code=error.code,
        code=code if isinstance(code, str) else None,
    )


def _parse_session(payload: dict) -> SupabaseSession:
    access_token = payload.get("access_token")
    refresh_token = payload.get("refresh_token")
    expires_in = payload.get("expires_in", 3600)
    user_payload = payload.get("user")
    if not isinstance(access_token, str) or not isinstance(refresh_token, str):
        raise SupabaseAuthError("Сессия не была создана")
    if not isinstance(user_payload, dict) or not isinstance(user_payload.get("id"), str):
        raise SupabaseAuthError("Ответ авторизации не содержит пользователя")
    email = user_payload.get("email")
    return SupabaseSession(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in if isinstance(expires_in, int) else 3600,
        user=SupabaseUser(
            id=user_payload["id"],
            email=email if isinstance(email, str) else None,
            study_language=_study_language_metadata(user_payload),
            polish_exam_goal=_polish_exam_goal_metadata(user_payload),
            spanish_level=_spanish_level_metadata(user_payload),
        ),
    )


def require_supabase_user(view):
    @wraps(view)
    def protected(request, *args, **kwargs):
        if request.supabase_user is None:
            return JsonResponse({"detail": "Authentication required"}, status=401)
        return view(request, *args, **kwargs)

    return protected
