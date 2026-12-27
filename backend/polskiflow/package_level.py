"""Per-course level preference (A1-B2) for Italian and English, backed by Supabase + signed cookie."""

from django.conf import settings
from django.core import signing

from polskiflow.course_preferences_store import load_course_levels, save_course_level

PACKAGE_COURSE_LEVELS = ("A1", "A2", "B1", "B2")
_COOKIE = "lingoflow_course_level"
_SALT = "lingoflow.course-level-v1"
_MAX_AGE = 180 * 24 * 60 * 60


def _cookie_name(course_id: str) -> str:
    return f"{_COOKIE}_{course_id.replace('-', '_')}"


def _cached_remote_levels(request) -> dict[str, str]:
    cached = getattr(request, "_course_levels_cache", None)
    if cached is not None:
        return cached
    user = getattr(request, "supabase_user", None)
    token = getattr(request, "supabase_access_token", None)
    levels = load_course_levels(token, str(user.id)) if user and token else {}
    setattr(request, "_course_levels_cache", levels)
    return levels


def package_course_level(request, course_id: str) -> str:
    user = getattr(request, "supabase_user", None)
    if not user or not course_id:
        return "A1"
    for cookie_name in (_cookie_name(course_id), _COOKIE):
        try:
            raw = request.get_signed_cookie(cookie_name, salt=_SALT, max_age=_MAX_AGE, default="")
            if raw:
                owner, saved_course, level = raw.split(":", 2)
                if owner == str(user.id) and saved_course == course_id and level in PACKAGE_COURSE_LEVELS:
                    return level
        except (signing.BadSignature, ValueError):
            pass
    remote_level = _cached_remote_levels(request).get(course_id, "")
    if remote_level in PACKAGE_COURSE_LEVELS:
        return remote_level
    return "A1"


def set_package_course_level(response, request, course_id: str, level: str) -> None:
    if level not in PACKAGE_COURSE_LEVELS:
        return
    user = getattr(request, "supabase_user", None)
    if not user:
        return
    response.set_signed_cookie(
        _cookie_name(course_id),
        f"{user.id}:{course_id}:{level}",
        salt=_SALT,
        max_age=_MAX_AGE,
        secure=getattr(settings, "AUTH_COOKIE_SECURE", not settings.DEBUG),
        httponly=True,
        samesite="Lax",
    )
    token = getattr(request, "supabase_access_token", None)
    if token:
        save_course_level(token, str(user.id), course_id, level)
        cached = getattr(request, "_course_levels_cache", None)
        if isinstance(cached, dict):
            cached[course_id] = level
