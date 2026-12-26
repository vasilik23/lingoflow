"""Per-course level preference (A1-B2) for Italian and English."""

from django.conf import settings
from django.core import signing

PACKAGE_COURSE_LEVELS = ("A1", "A2", "B1", "B2")
_COOKIE = "lingoflow_course_level"
_SALT = "lingoflow.course-level-v1"
_MAX_AGE = 180 * 24 * 60 * 60


def _cookie_name(course_id: str) -> str:
    return f"{_COOKIE}_{course_id.replace('-', '_')}"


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
    return "A1"


def set_package_course_level(response, request, course_id: str, level: str) -> None:
    response.set_signed_cookie(
        _cookie_name(course_id),
        f"{request.supabase_user.id}:{course_id}:{level}",
        salt=_SALT,
        max_age=_MAX_AGE,
        secure=not settings.DEBUG,
        httponly=True,
        samesite="Lax",
    )
