"""Privacy-preserving best-effort throttling for public auth forms."""

from django.conf import settings
from django.core.cache import cache
from django.utils.crypto import salted_hmac


def consume_auth_attempt(request, action: str, email: str) -> tuple[bool, int]:
    limits = settings.AUTH_FORM_RATE_LIMITS
    limit, window = limits[action]
    address = _client_address(request)
    account = email.strip().casefold()

    # Retain the stricter account+address limit, and also bound each axis
    # independently. Broader limits leave room for shared networks and retries.
    if not _allow(action, "pair", f"{address}\0{account}", limit, window):
        return False, window
    if not _allow(action, "source", address, max(10, limit * 5), window):
        return False, window
    return _allow(action, "account", account, max(4, limit * 2), window), window


def _allow(action: str, scope: str, value: str, limit: int, window: int) -> bool:
    # Count opaque identities only; raw emails and addresses never enter keys.
    identity = f"{action}\0{scope}\0{value}"
    digest = salted_hmac("polskiflow.auth-rate-limit", identity).hexdigest()
    key = f"auth-rate:{action}:{digest}"
    if cache.add(key, 1, timeout=window):
        return True
    try:
        attempts = cache.incr(key)
    except ValueError:
        # The entry can expire between add and incr. Don't overwrite a
        # counter that a concurrent request already recreated.
        if cache.add(key, 1, timeout=window):
            return True
        try:
            attempts = cache.incr(key)
        except ValueError:
            return False
    return attempts <= limit


def _client_address(request) -> str:
    if getattr(settings, "TRUST_X_FORWARDED_FOR", False) or getattr(settings, "VERCEL", False):
        vercel_ip = request.META.get("HTTP_X_VERCEL_FORWARDED_FOR", "").strip()
        if vercel_ip:
            return vercel_ip.split(",")[-1].strip()
        real_ip = request.META.get("HTTP_X_REAL_IP", "").strip()
        if real_ip:
            return real_ip
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            parts = [part.strip() for part in forwarded.split(",") if part.strip()]
            if parts:
                return parts[-1]
    return request.META.get("REMOTE_ADDR", "unknown")
