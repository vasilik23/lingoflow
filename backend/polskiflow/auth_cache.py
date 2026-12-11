"""Private web response headers and short-lived verified-token cache helpers."""

from __future__ import annotations

import hashlib
import threading
import time

from django.core.cache import cache

_USER_CACHE_PREFIX = "supabase-auth:user:v1:"
_REVOKED_CACHE_PREFIX = "supabase-auth:revoked:v1:"
_METADATA_STALE_PREFIX = "supabase-auth:meta-stale:v1:"

# Small process-local fallback for revocations in case the shared cache backend
# raises an error; entries expire automatically and are bounded in size.
_FALLBACK_LOCK = threading.Lock()
_FALLBACK_REVOKED: dict[str, float] = {}
_FALLBACK_MAX_ENTRIES = 1024


class PrivateWebCacheMiddleware:
    """Prevent browser or shared caches from storing authenticated HTML.

    Run outside the auth and view middleware, so the final response can be
    classified using the resolved user, including HTML redirects and errors.
    API responses and static files keep their own cache contracts.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        path = request.path_info.rstrip("/")
        content_type = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        is_private_html = (
            not request.path_info.startswith(("/api/", "/static/"))
            and getattr(request, "supabase_user", None) is not None
            and content_type in {"text/html", "application/xhtml+xml"}
        )
        if path in {"/login", "/register"} or is_private_html:
            response["Cache-Control"] = "private, no-store"
            response["Pragma"] = "no-cache"
            response["Expires"] = "0"
            # An explicit edge policy takes precedence over Cache-Control.
            for header in ("CDN-Cache-Control", "Vercel-CDN-Cache-Control"):
                if header in response:
                    response[header] = "private, no-store"
        return response


def _hash_parts(*parts: str) -> str:
    hasher = hashlib.sha256()
    for part in parts:
        hasher.update(part.encode("utf-8"))
        hasher.update(b"\x00")
    return hasher.hexdigest()


def _user_cache_key(supabase_url: str, anon_key: str, token: str) -> str:
    return _USER_CACHE_PREFIX + _hash_parts(supabase_url.rstrip("/"), anon_key, token)


def _revoked_key(supabase_url: str, token: str) -> str:
    return _REVOKED_CACHE_PREFIX + _hash_parts(supabase_url.rstrip("/"), token)


def _metadata_stale_key(supabase_url: str, token: str) -> str:
    return _METADATA_STALE_PREFIX + _hash_parts(supabase_url.rstrip("/"), token)


def _prune_fallback_locked(now: float) -> None:
    expired = [key for key, exp in _FALLBACK_REVOKED.items() if exp <= now]
    for key in expired:
        _FALLBACK_REVOKED.pop(key, None)
    while len(_FALLBACK_REVOKED) >= _FALLBACK_MAX_ENTRIES:
        oldest = next(iter(_FALLBACK_REVOKED))
        _FALLBACK_REVOKED.pop(oldest, None)


def clear_auth_cache_fallback() -> None:
    with _FALLBACK_LOCK:
        _FALLBACK_REVOKED.clear()


def is_token_revoked(supabase_url: str, token: str) -> bool:
    if not token:
        return False
    key = _revoked_key(supabase_url, token)
    now = time.time()
    with _FALLBACK_LOCK:
        fallback_exp = _FALLBACK_REVOKED.get(key)
        if fallback_exp is not None:
            if fallback_exp > now:
                return True
            _FALLBACK_REVOKED.pop(key, None)
    try:
        return bool(cache.get(key))
    except Exception:
        return False


def revoke_token(
    supabase_url: str,
    anon_key: str,
    token: str,
    *,
    ttl: int = 3600,
) -> None:
    if not token:
        return
    effective_ttl = max(1, int(ttl))
    user_key = _user_cache_key(supabase_url, anon_key, token)
    revoked_key = _revoked_key(supabase_url, token)
    now = time.time()
    with _FALLBACK_LOCK:
        _prune_fallback_locked(now)
        _FALLBACK_REVOKED[revoked_key] = now + effective_ttl
    try:
        cache.delete(user_key)
        cache.set(revoked_key, True, timeout=effective_ttl)
    except Exception:
        pass


def invalidate_cached_user(
    supabase_url: str,
    anon_key: str,
    token: str,
    *,
    mark_metadata_stale: bool = False,
    ttl: int = 3600,
) -> None:
    if not token:
        return
    user_key = _user_cache_key(supabase_url, anon_key, token)
    try:
        cache.delete(user_key)
        if mark_metadata_stale:
            cache.set(
                _metadata_stale_key(supabase_url, token),
                True,
                timeout=max(1, int(ttl)),
            )
    except Exception:
        pass


def is_metadata_stale(supabase_url: str, token: str) -> bool:
    if not token:
        return False
    try:
        return bool(cache.get(_metadata_stale_key(supabase_url, token)))
    except Exception:
        return False


def get_cached_user(
    supabase_url: str,
    anon_key: str,
    token: str,
    *,
    ttl: int,
):
    if ttl <= 0 or not token:
        return None
    if is_token_revoked(supabase_url, token):
        return None
    key = _user_cache_key(supabase_url, anon_key, token)
    try:
        entry = cache.get(key)
    except Exception:
        return None
    if not isinstance(entry, tuple) or len(entry) != 2:
        return None
    user, expires_at = entry
    if expires_at is not None and time.time() >= expires_at:
        try:
            cache.delete(key)
        except Exception:
            pass
        return None
    return user


def set_cached_user(
    supabase_url: str,
    anon_key: str,
    token: str,
    user,
    *,
    ttl: int,
    token_exp: float | None = None,
) -> None:
    if ttl <= 0 or not token or user is None:
        return
    now = time.time()
    expires_at: float | None = now + ttl
    effective_ttl = float(ttl)
    if token_exp is not None:
        remaining = token_exp - now
        if remaining <= 0:
            return
        if remaining < effective_ttl:
            effective_ttl = remaining
            expires_at = token_exp
    timeout = max(1, int(effective_ttl))
    key = _user_cache_key(supabase_url, anon_key, token)
    try:
        cache.set(key, (user, expires_at), timeout=timeout)
    except Exception:
        pass
