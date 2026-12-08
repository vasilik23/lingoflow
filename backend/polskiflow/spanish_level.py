"""A course-only preference, independent of Polish progress and authorization."""

from hashlib import sha256

from django.conf import settings
from django.core import signing

SPANISH_LEVELS = ("A1", "A2", "B1", "B2")
SPANISH_LEVEL_METADATA = "lingoflow_spanish_level"
_COOKIE = "lingoflow_es_level_receipt"
_SALT = "lingoflow.es-level-v1"
_MAX_AGE = 3600


def _token_key(request):
    token = getattr(request, "supabase_access_token", "") or ""
    return sha256(token.encode()).hexdigest() if token else ""


def spanish_level_preference(request):
    user = getattr(request, "supabase_user", None)
    if not user:
        return ""
    # JWT user metadata can lag a successful profile save until the token rotates.
    # This receipt applies only to the same authenticated session and user.
    try:
        receipt = request.get_signed_cookie(_COOKIE, salt=_SALT, max_age=_MAX_AGE, default="")
        if receipt:
            owner, token_key, level = receipt.split(":", 2)
            if owner == user.id and token_key and token_key == _token_key(request) and level in ("", *SPANISH_LEVELS):
                return level
    except (signing.BadSignature, ValueError):
        pass
    level = getattr(user, "spanish_level", "")
    return level if level in SPANISH_LEVELS else ""


def set_spanish_level_receipt(response, request, level):
    response.set_signed_cookie(
        _COOKIE, f"{request.supabase_user.id}:{_token_key(request)}:{level}",
        salt=_SALT, max_age=_MAX_AGE, secure=not settings.DEBUG, httponly=True, samesite="Lax",
    )


def clear_spanish_level_receipt(response):
    response.delete_cookie(_COOKIE, path="/", samesite="Lax")
