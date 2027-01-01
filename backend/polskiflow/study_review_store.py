"""Small, owner-scoped lesson/review state for non-Polish courses.

Only stable lesson IDs and dates are persisted; review phrase text lives in the
lesson catalogue. None means unavailable, not an empty or cleared account.
"""
from dataclasses import dataclass
from datetime import date
import json
import re
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request

from django.conf import settings

from polskiflow.supabase_http import supabase_urlopen as urlopen

_TABLE = "study_lesson_state"
_RPC = "rpc/apply_study_lesson_action"
_FIELDS = "user_id,study_language,lesson_id,completed_on,due_on,last_reviewed_on"
_LANGUAGE = re.compile(r"[a-z]{2,3}(?:-[a-z0-9]{2,8}){0,2}")
_LESSON = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_PAGE_SIZE = 200
_MAX_PAGES = 20


@dataclass(frozen=True)
class StudyRow:
    lesson_id: str
    completed_on: date | None = None
    due_on: date | None = None
    last_reviewed_on: date | None = None


def load_study_rows(
    access_token: str | None, user_id: str, language: str
) -> dict[str, StudyRow] | None:
    if not _configured(access_token, user_id, language):
        return None

    result: dict[str, StudyRow] = {}
    last_id: str | None = None
    for _ in range(_MAX_PAGES):
        query = {
            "select": _FIELDS,
            "user_id": f"eq.{user_id}",
            "study_language": f"eq.{language}",
            "order": "lesson_id.asc",
            "limit": str(_PAGE_SIZE),
        }
        if last_id is not None:
            query["lesson_id"] = f"gt.{last_id}"
        rows = _request(f"{_TABLE}?{urlencode(query)}", access_token)
        if rows is None:
            return None
        try:
            for raw in rows:
                row = _parse_row(raw, user_id, language)
                if row.lesson_id in result:
                    return None
                result[row.lesson_id] = row
                last_id = row.lesson_id
        except ValueError:
            return None
        if len(rows) < _PAGE_SIZE:
            return result
    return None  # Do not silently report only a prefix of the account's data.



def study_rows_for_export(
    rows: dict[str, StudyRow] | None, language: str
) -> list[dict[str, str | None]] | None:
    """Serialize only study metadata; preserve unavailable vs genuinely empty."""
    if rows is None:
        return None
    return [
        {
            "study_language": language,
            "lesson_id": row.lesson_id,
            "completed_on": row.completed_on.isoformat() if row.completed_on else None,
            "due_on": row.due_on.isoformat() if row.due_on else None,
            "last_reviewed_on": row.last_reviewed_on.isoformat() if row.last_reviewed_on else None,
        }
        for _, row in sorted(rows.items())
    ]


def finish_study_lesson(
    access_token: str | None, user_id: str, language: str, lesson_id: str, today: date
) -> StudyRow | None:
    return _action(access_token, user_id, language, lesson_id, "finish", today)


def save_study_phrase(
    access_token: str | None, user_id: str, language: str, lesson_id: str, today: date
) -> StudyRow | None:
    return _action(access_token, user_id, language, lesson_id, "save", today)


def unsave_study_phrase(
    access_token: str | None, user_id: str, language: str, lesson_id: str
) -> bool | None:
    """Clear a saved review schedule using the existing owner-scoped UPDATE grant."""
    if not _configured(access_token, user_id, language) or not _valid_lesson(lesson_id):
        return None
    query = urlencode({
        "user_id": f"eq.{user_id}",
        "study_language": f"eq.{language}",
        "lesson_id": f"eq.{lesson_id}",
    })
    rows = _request(
        f"{_TABLE}?{query}",
        access_token,
        {"due_on": None, "last_reviewed_on": None},
        method="PATCH",
        extra_headers={"Prefer": "return=representation"},
    )
    if rows is None or len(rows) > 1:
        return None
    if len(rows) == 1:
        try:
            row = _parse_row(rows[0], user_id, language)
        except ValueError:
            return None
        if row.lesson_id != lesson_id or row.due_on is not None or row.last_reviewed_on is not None:
            return None
    return True


def complete_study_review(
    access_token: str | None, user_id: str, language: str, lesson_id: str, today: date,
    *, rating: str | None = None,
) -> StudyRow | None:
    action = {None: "review", "hard": "review_hard", "recalled": "review_recalled"}.get(rating)
    if action is None or (rating is not None and language not in {"es", "en", "it-pilot"}):
        return None
    result = _action(access_token, user_id, language, lesson_id, action, today)
    if result is None and rating is not None and language != "es":
        return _action(access_token, user_id, language, lesson_id, "review", today)
    return result


def import_study_review_due(
    access_token: str | None, user_id: str, language: str, lesson_id: str,
    due_on: date, today: date,
) -> StudyRow | None:
    """Import an already verified signed café cookie; an existing schedule wins."""
    if (language, lesson_id) != ("es", "cafe") or type(due_on) is not date or type(today) is not date:
        return None
    if not -31 <= (due_on - today).days <= 1:
        return None
    return _action(access_token, user_id, language, lesson_id, "import", today, due_on)


def _action(
    access_token: str | None, user_id: str, language: str, lesson_id: str,
    action: str, today: date, legacy_due: date | None = None,
) -> StudyRow | None:
    if not _configured(access_token, user_id, language) or not _valid_lesson(lesson_id) or type(today) is not date:
        return None
    payload = {
        "p_study_language": language,
        "p_lesson_id": lesson_id,
        "p_action": action,
        "p_today": today.isoformat(),
    }
    if legacy_due is not None:
        payload["p_legacy_due_on"] = legacy_due.isoformat()
    rows = _request(_RPC, access_token, payload)
    if rows is None or len(rows) != 1:
        return None
    try:
        row = _parse_row(rows[0], user_id, language)
    except ValueError:
        return None
    return row if row.lesson_id == lesson_id else None


def _configured(access_token, user_id, language):
    return (
        bool(settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY and access_token)
        and isinstance(user_id, str)
        and bool(user_id)
        and isinstance(language, str)
        and _LANGUAGE.fullmatch(language) is not None
    )


def _valid_lesson(lesson_id):
    return isinstance(lesson_id, str) and _LESSON.fullmatch(lesson_id) is not None


def _parse_row(raw, user_id, language):
    if not isinstance(raw, dict) or raw.get("user_id") != user_id or raw.get("study_language") != language:
        raise ValueError("Invalid study state scope")
    lesson_id = raw.get("lesson_id")
    if not _valid_lesson(lesson_id):
        raise ValueError("Invalid study lesson")
    completed, due, reviewed = (_read_date(raw, key) for key in ("completed_on", "due_on", "last_reviewed_on"))
    if reviewed is not None and (due is None or reviewed >= due):
        raise ValueError("Invalid study review state")
    return StudyRow(lesson_id, completed, due, reviewed)


def _read_date(row, key):
    if key not in row:
        raise ValueError("Missing state field")
    value = row[key]
    if value is None:
        return None
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise ValueError("Invalid study date")
    return date.fromisoformat(value)


def _request(path, access_token, payload=None, *, method=None, extra_headers=None):
    headers = {
        "apikey": settings.SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)
    request = Request(
        f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/{path}",
        data=json.dumps(payload).encode() if payload is not None else None,
        headers=headers,
        method=method or ("POST" if payload is not None else "GET"),
    )
    try:
        with urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
            rows = json.load(response)
    except (URLError, TimeoutError, ValueError, UnicodeError):
        return None
    return rows if isinstance(rows, list) else None
