"""Pure-stdlib JWKS caching and ES256/RS256 JWT verification for Supabase Auth.

Zero external crypto dependencies are required so Vercel serverless cold starts
stay fast. Only public-key signature verification is performed here.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request

from django.conf import settings
from django.core.cache import cache

from polskiflow.supabase_http import DEFAULT_SSL_CONTEXT, supabase_urlopen as urlopen

_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_JWKS_CACHE_PREFIX = "supabase-auth:jwks:v1:"
_REFRESH_COOLDOWN_SECONDS = 30.0
_ERROR_COOLDOWN_SECONDS = 15.0

# ASN.1 DER DigestInfo prefix for SHA-256 (RFC 8017 Section 9.2)
_SHA256_DIGEST_INFO_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")

# NIST P-256 (secp256r1) curve parameters for ES256
_P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_P256_A = _P256_P - 3
_P256_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_P256_GX = 0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296
_P256_GY = 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5

_LOCK = threading.Lock()
_LOCAL_JWKS: dict[str, tuple[list[dict], float]] = {}
_LAST_FETCH_AT: dict[str, float] = {}
_ERROR_UNTIL: dict[str, float] = {}


def clear_jwks_cache() -> None:
    """Clear in-process JWKS state (primarily for tests)."""
    with _LOCK:
        _LOCAL_JWKS.clear()
        _LAST_FETCH_AT.clear()
        _ERROR_UNTIL.clear()


def _b64url_decode(segment: str) -> bytes | None:
    if not isinstance(segment, str) or not segment or _B64URL_RE.fullmatch(segment) is None:
        return None
    padded = segment + "=" * (-len(segment) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return None


def _jwks_cache_key(supabase_url: str) -> str:
    digest = hashlib.sha256(supabase_url.rstrip("/").encode("utf-8")).hexdigest()
    return _JWKS_CACHE_PREFIX + digest


# --- NIST P-256 Jacobian point arithmetic for ES256 verification ---


def _p256_is_on_curve(x: int, y: int) -> bool:
    if not (0 <= x < _P256_P and 0 <= y < _P256_P):
        return False
    return (y * y - (x * x * x + _P256_A * x + _P256_B)) % _P256_P == 0


def _p256_double(pt: tuple[int, int, int]) -> tuple[int, int, int]:
    x1, y1, z1 = pt
    if z1 == 0 or y1 == 0:
        return (0, 1, 0)
    p = _P256_P
    s = (4 * x1 * y1 * y1) % p
    z1_sq = (z1 * z1) % p
    # Since a = -3 mod p: m = 3 * (x1 - z1^2) * (x1 + z1^2)
    m = (3 * (x1 - z1_sq) * (x1 + z1_sq)) % p
    x3 = (m * m - 2 * s) % p
    y1_sq = (y1 * y1) % p
    y3 = (m * (s - x3) - 8 * y1_sq * y1_sq) % p
    z3 = (2 * y1 * z1) % p
    return (x3, y3, z3)


def _p256_add(p1: tuple[int, int, int], p2: tuple[int, int, int]) -> tuple[int, int, int]:
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    if z1 == 0:
        return p2
    if z2 == 0:
        return p1
    p = _P256_P
    z1_sq = (z1 * z1) % p
    z2_sq = (z2 * z2) % p
    u1 = (x1 * z2_sq) % p
    u2 = (x2 * z1_sq) % p
    s1 = (y1 * z2 * z2_sq) % p
    s2 = (y2 * z1 * z1_sq) % p
    if u1 == u2:
        if s1 != s2:
            return (0, 1, 0)
        return _p256_double(p1)
    h = (u2 - u1) % p
    r = (s2 - s1) % p
    h_sq = (h * h) % p
    h_cu = (h * h_sq) % p
    u1_h_sq = (u1 * h_sq) % p
    x3 = (r * r - h_cu - 2 * u1_h_sq) % p
    y3 = (r * (u1_h_sq - x3) - s1 * h_cu) % p
    z3 = (h * z1 * z2) % p
    return (x3, y3, z3)


def _p256_mul(k: int, x: int, y: int) -> tuple[int, int, int]:
    k %= _P256_N
    if k == 0:
        return (0, 1, 0)
    result = (0, 1, 0)
    addend = (x, y, 1)
    while k:
        if k & 1:
            result = _p256_add(result, addend)
        addend = _p256_double(addend)
        k >>= 1
    return result


def verify_es256_signature(signing_input: bytes, signature: bytes, jwk: dict) -> bool:
    """Verify a JWS ES256 (ECDSA P-256 + SHA-256) signature against a JWK."""
    if jwk.get("kty") != "EC" or jwk.get("crv") != "P-256":
        return False
    if len(signature) != 64:
        return False
    x_bytes = _b64url_decode(jwk.get("x", ""))
    y_bytes = _b64url_decode(jwk.get("y", ""))
    if x_bytes is None or y_bytes is None or len(x_bytes) > 32 or len(y_bytes) > 32:
        return False
    qx = int.from_bytes(x_bytes, "big")
    qy = int.from_bytes(y_bytes, "big")
    if not _p256_is_on_curve(qx, qy):
        return False

    r = int.from_bytes(signature[:32], "big")
    s = int.from_bytes(signature[32:], "big")
    if not (1 <= r < _P256_N and 1 <= s < _P256_N):
        return False

    z = int.from_bytes(hashlib.sha256(signing_input).digest(), "big")
    w = pow(s, -1, _P256_N)
    u1 = (z * w) % _P256_N
    u2 = (r * w) % _P256_N
    x_jac, _y_jac, z_jac = _p256_add(
        _p256_mul(u1, _P256_GX, _P256_GY),
        _p256_mul(u2, qx, qy),
    )
    if z_jac == 0:
        return False
    z_inv = pow(z_jac, -1, _P256_P)
    x_affine = (x_jac * z_inv * z_inv) % _P256_P
    return (x_affine % _P256_N) == r


def verify_rs256_signature(signing_input: bytes, signature: bytes, jwk: dict) -> bool:
    """Verify a JWS RS256 (RSASSA-PKCS1-v1_5 + SHA-256) signature against a JWK."""
    if jwk.get("kty") != "RSA":
        return False
    n_bytes = _b64url_decode(jwk.get("n", ""))
    e_bytes = _b64url_decode(jwk.get("e", ""))
    if not n_bytes or not e_bytes:
        return False
    n = int.from_bytes(n_bytes, "big")
    e = int.from_bytes(e_bytes, "big")
    if n.bit_length() < 1024 or e < 3 or e % 2 == 0:
        return False
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    s_int = int.from_bytes(signature, "big")
    if s_int >= n:
        return False

    em = pow(s_int, e, n).to_bytes(k, "big")
    digest = hashlib.sha256(signing_input).digest()
    t = _SHA256_DIGEST_INFO_PREFIX + digest
    ps_len = k - len(t) - 3
    if ps_len < 8:
        return False
    expected_em = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + t
    return hmac.compare_digest(em, expected_em)


# --- JWKS fetching and caching ---


def _fetch_jwks(supabase_url: str) -> list[dict] | None:
    base = supabase_url.rstrip("/")
    now = time.monotonic()
    with _LOCK:
        error_until = _ERROR_UNTIL.get(base, 0.0)
        if now < error_until:
            return None
        _LAST_FETCH_AT[base] = now

    timeout = float(getattr(settings, "SUPABASE_JWKS_TIMEOUT", 3.0))
    ttl = max(60, int(getattr(settings, "SUPABASE_JWKS_CACHE_TTL", 3600)))
    req = Request(
        f"{base}/auth/v1/.well-known/jwks.json",
        headers={"Accept": "application/json"},
    )
    try:
        with urlopen(req, timeout=timeout, context=DEFAULT_SSL_CONTEXT) as response:
            payload = json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError):
        with _LOCK:
            _ERROR_UNTIL[base] = time.monotonic() + _ERROR_COOLDOWN_SECONDS
        return None

    keys = payload.get("keys") if isinstance(payload, dict) else None
    if not isinstance(keys, list):
        with _LOCK:
            _ERROR_UNTIL[base] = time.monotonic() + _ERROR_COOLDOWN_SECONDS
        return None

    valid_keys = [k for k in keys if isinstance(k, dict)]
    expires_at = time.monotonic() + ttl
    with _LOCK:
        _LOCAL_JWKS[base] = (valid_keys, expires_at)
        _ERROR_UNTIL.pop(base, None)
    try:
        cache.set(_jwks_cache_key(base), valid_keys, timeout=ttl)
    except Exception:
        pass
    return valid_keys


def get_jwks_keys(supabase_url: str, *, force_refresh: bool = False) -> list[dict] | None:
    """Return cached JWKS keys for supabase_url, fetching on miss or allowed refresh."""
    base = supabase_url.rstrip("/")
    now = time.monotonic()
    if not force_refresh:
        with _LOCK:
            local_entry = _LOCAL_JWKS.get(base)
            if local_entry is not None and now < local_entry[1]:
                return local_entry[0]
        try:
            cached = cache.get(_jwks_cache_key(base))
        except Exception:
            cached = None
        if isinstance(cached, list):
            ttl = max(60, int(getattr(settings, "SUPABASE_JWKS_CACHE_TTL", 3600)))
            with _LOCK:
                _LOCAL_JWKS[base] = (cached, now + min(ttl, 300))
            return cached
    else:
        with _LOCK:
            last_fetch = _LAST_FETCH_AT.get(base, 0.0)
            if (now - last_fetch) < _REFRESH_COOLDOWN_SECONDS:
                local_entry = _LOCAL_JWKS.get(base)
                return local_entry[0] if local_entry is not None else None

    return _fetch_jwks(base)


def _match_jwk(keys: list[dict], *, alg: str, kid: str | None) -> list[dict]:
    expected_kty = "EC" if alg == "ES256" else "RSA"
    candidates: list[dict] = []
    for key in keys:
        if key.get("kty") != expected_kty:
            continue
        use = key.get("use")
        if use is not None and use != "sig":
            continue
        key_alg = key.get("alg")
        if key_alg is not None and key_alg != alg:
            continue
        if kid is not None:
            if key.get("kid") == kid:
                candidates.append(key)
        else:
            candidates.append(key)
    return candidates


def verify_jwks_jwt(
    token: str,
    supabase_url: str,
    claims_validator,
) -> tuple[str, object | None]:
    """Verify an ES256/RS256 JWT using Supabase JWKS.

    Returns a tuple (status, user):
    - ("verified", user): signature and claims are valid.
    - ("invalid", None): malformed JWT, unsupported 'none' alg, bad signature, or invalid claims.
    - ("fallback", None): JWKS unavailable, key rotation unresolved, or non-asymmetric alg;
      caller should safely fall back to /auth/v1/user.
    """
    parts = token.split(".")
    if len(parts) != 3:
        return ("fallback", None)
    header_b64, payload_b64, sig_b64 = parts
    header_bytes = _b64url_decode(header_b64)
    payload_bytes = _b64url_decode(payload_b64)
    sig_bytes = _b64url_decode(sig_b64)
    if header_bytes is None or payload_bytes is None or sig_bytes is None:
        return ("fallback", None)
    try:
        header = json.loads(header_bytes.decode("utf-8"))
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ("fallback", None)
    if not isinstance(header, dict) or not isinstance(payload, dict):
        return ("fallback", None)

    alg = header.get("alg")
    if isinstance(alg, str) and alg.lower() == "none":
        return ("invalid", None)
    if alg not in ("ES256", "RS256"):
        return ("fallback", None)

    typ = header.get("typ")
    if typ is not None and (not isinstance(typ, str) or typ.upper() != "JWT"):
        return ("invalid", None)

    kid = header.get("kid")
    if kid is not None and not isinstance(kid, str):
        return ("invalid", None)

    keys = get_jwks_keys(supabase_url, force_refresh=False)
    if keys is None:
        return ("fallback", None)

    candidates = _match_jwk(keys, alg=alg, kid=kid)
    if not candidates and kid is not None:
        refreshed = get_jwks_keys(supabase_url, force_refresh=True)
        if refreshed is None:
            return ("fallback", None)
        candidates = _match_jwk(refreshed, alg=alg, kid=kid)

    if not candidates:
        return ("fallback", None)

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    verifier = verify_es256_signature if alg == "ES256" else verify_rs256_signature
    if not any(verifier(signing_input, sig_bytes, jwk) for jwk in candidates):
        return ("invalid", None)

    user = claims_validator(payload, supabase_url)
    if user is None:
        return ("invalid", None)
    return ("verified", user)
