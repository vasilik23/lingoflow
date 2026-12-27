"""Owner-scoped per-course level persistence in Supabase (public.user_course_preferences)."""

from datetime import datetime, timezone
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request

from django.conf import settings

from polskiflow.supabase_http import supabase_urlopen as urlopen

_COURSE_RE = re.compile(r"^[a-z]{2,3}(-[a-z0-9]{2,8}){0,2}$")
_VALID_LEVELS = frozenset({"A1", "A2", "B1", "B2", "C1", "C2"})


def _configured(access_token: str | None, user_id: str | None) -> bool:
    return bool(
        settings.SUPABASE_URL
        and settings.SUPABASE_ANON_KEY
        and access_token
        and isinstance(user_id, str)
        and user_id
    )


def _headers(access_token: str, *, prefer: str = "") -> dict[str, str]:
    headers = {
        "apikey": settings.SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    if prefer:
        headers["Content-Type"] = "application/json"
        headers["Prefer"] = prefer
    return headers


def load_course_levels(access_token: str | None, user_id: str | None) -> dict[str, str]:
    """Load saved per-course CEFR levels for the authenticated owner."""
    if not _configured(access_token, user_id):
        return {}
    query = urlencode({"select": "course_id,level", "user_id": f"eq.{user_id}"})
    url = f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/user_course_preferences?{query}"
    req = Request(url, method="GET", headers=_headers(access_token))
    try:
        with urlopen(req, timeout=2.5) as response:
            rows = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, OSError, ValueError):
        return {}
    if not isinstance(rows, list):
        return {}
    levels: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        course_id = row.get("course_id")
        level = row.get("level")
        if (
            isinstance(course_id, str)
            and _COURSE_RE.fullmatch(course_id)
            and isinstance(level, str)
            and level in _VALID_LEVELS
        ):
            levels[course_id] = level
    return levels


def save_course_level(
    access_token: str | None,
    user_id: str | None,
    course_id: str,
    level: str,
) -> bool:
    """Upsert one owner-scoped per-course CEFR level."""
    if (
        not _configured(access_token, user_id)
        or not isinstance(course_id, str)
        or not _COURSE_RE.fullmatch(course_id)
        or level not in _VALID_LEVELS
    ):
        return False
    url = f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/user_course_preferences?on_conflict=user_id,course_id"
    payload = {
        "user_id": user_id,
        "course_id": course_id,
        "level": level,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers=_headers(access_token, prefer="resolution=merge-duplicates"),
    )
    try:
        with urlopen(req, timeout=2.5):
            return True
    except (HTTPError, URLError, OSError, ValueError):
        return False
