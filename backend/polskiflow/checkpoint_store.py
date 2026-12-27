"""Owner-scoped checkpoint badges, separate from lesson participation metrics."""

import json
import re
from datetime import date
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request

from django.conf import settings

from polskiflow.supabase_http import supabase_urlopen

_TABLE = "checkpoint_completions"
_FIELDS = "user_id,course_id,level,unit_id,completed_on"
_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,95}")
_LEVELS = {
    "pl": {"A1", "A2", "B1", "B2", "C1", "C2"},
    "es": {"A1", "A2", "B1", "B2"},
    "en": {"A1", "A2", "B1", "B2"},
    "it-pilot": {"A1", "A2", "B1", "B2"},
}
_LIMIT = 500


def _reference_valid(course, level, unit_id):
    return level in _LEVELS.get(course, ()) and isinstance(unit_id, str) and _ID.fullmatch(unit_id)


def _settings_ready(token):
    return settings.CHECKPOINT_ACCOUNT_SYNC_ENABLED and token and settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY


def _request(query, headers, *, data=None, method="GET"):
    path = f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/{_TABLE}"
    if query:
        path += f"?{urlencode(query)}"
    return Request(path, headers=headers, data=data, method=method)


def _rows(token, owner, course, *, level=None, unit_id=None):
    if not (_settings_ready(token) and owner and course in _LEVELS):
        return None
    query = {
        "select": _FIELDS, "user_id": f"eq.{owner}", "course_id": f"eq.{course}",
        "order": "level.asc,unit_id.asc", "limit": str(_LIMIT),
    }
    if level is not None:
        query["level"] = f"eq.{level}"
    if unit_id is not None:
        query["unit_id"] = f"eq.{unit_id}"
    try:
        request = _request(query, {
            "apikey": settings.SUPABASE_ANON_KEY, "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        })
        with supabase_urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
            rows = json.load(response)
        if not isinstance(rows, list) or len(rows) >= _LIMIT:
            return None
        confirmed = {}
        for row in rows:
            key = row["level"], row["unit_id"]
            if (row["user_id"] != owner or row["course_id"] != course or not _reference_valid(course, *key)
                    or key in confirmed or (level is not None and level != key[0])
                    or (unit_id is not None and unit_id != key[1])):
                return None
            raw_day = row["completed_on"]
            day = date.fromisoformat(raw_day)
            if day.isoformat() != raw_day:
                return None
            confirmed[key] = day
        return confirmed
    except (URLError, TimeoutError, ValueError, UnicodeError, KeyError, TypeError):
        return None


def load_checkpoint_completions(request, course):
    """Memoize each authenticated account/course snapshot for the current page."""
    cache = getattr(request, "_checkpoint_completions", None)
    if cache is None:
        cache = request._checkpoint_completions = {}
    if course not in cache:
        cache[course] = _rows(request.supabase_access_token, request.supabase_user.id, course)
    return cache[course]


def save_checkpoint_completion(request, course, level, unit_id, today):
    """Write only after server-side grading. Confirm through the owner's RLS read."""
    token, owner = request.supabase_access_token, request.supabase_user.id
    if not (_settings_ready(token) and owner and _reference_valid(course, level, unit_id)):
        return None
    writer = settings.SUPABASE_CHECKPOINT_WRITE_KEY
    if writer.startswith("sb_secret_"):
        body = json.dumps({
            "user_id": owner, "course_id": course, "level": level, "unit_id": unit_id,
            "completed_on": today.isoformat(),
        }).encode()
        query = {"on_conflict": "user_id,course_id,level,unit_id"}
        headers = {
            "apikey": writer, "Content-Type": "application/json",
            "Prefer": "resolution=ignore-duplicates,return=minimal",
        }
        try:
            with supabase_urlopen(_request(query, headers, data=body, method="POST"),
                                  timeout=settings.SUPABASE_AUTH_TIMEOUT):
                pass
        except (URLError, TimeoutError):
            pass  # The write may have arrived. The owner read below is authoritative.
    rows = _rows(token, owner, course, level=level, unit_id=unit_id)
    return rows.get((level, unit_id)) if rows is not None else None


def checkpoint_completion_status(request, course, level, unit_id, *, passed, today):
    if not passed:
        return "not_passed", None
    if not settings.CHECKPOINT_ACCOUNT_SYNC_ENABLED:
        return "disabled", None
    day = save_checkpoint_completion(request, course, level, unit_id, today)
    return ("saved", day) if day is not None else ("unconfirmed", None)
