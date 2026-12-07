"""Single-RPC Today snapshot reader with safe fallback to parallel REST reads."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request

from django.conf import settings

from polskiflow.progress_store import DashboardProgress, build_dashboard_progress
from polskiflow.supabase_http import supabase_urlopen as urlopen

_MISSING_RPC_TTL_SECONDS = 60.0
_LOCK = threading.Lock()
_RPC_MISSING_UNTIL: dict[str, float] = {}


def clear_today_snapshot_rpc_state() -> None:
    """Reset the missing-RPC negative cache (primarily for tests)."""
    with _LOCK:
        _RPC_MISSING_UNTIL.clear()


@dataclass(frozen=True)
class TodaySnapshot:
    dashboard: DashboardProgress
    personal_words: list[dict]
    latest_draft: dict | None
    mistakes: list[dict]


def load_today_snapshot(
    access_token: str | None,
    user_id: str,
    fallback_name: str,
) -> TodaySnapshot | None:
    """Fetch Today screen data in one RLS-enforced SQL RPC call.

    Returns None when the RPC is disabled, not yet migrated in Supabase (404),
    or temporarily unavailable, allowing callers to fall back seamlessly to
    the individual PostgREST reads.
    """
    if not getattr(settings, "TODAY_SNAPSHOT_RPC_ENABLED", True):
        return None
    if not (settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY and access_token):
        return None

    base = settings.SUPABASE_URL.rstrip("/")
    now = time.monotonic()
    with _LOCK:
        if now < _RPC_MISSING_UNTIL.get(base, 0.0):
            return None

    req = Request(
        f"{base}/rest/v1/rpc/learner_today_snapshot",
        data=b"{}",
        method="POST",
        headers={
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
            payload = json.load(response)
    except HTTPError as exc:
        if exc.code == 404:
            with _LOCK:
                _RPC_MISSING_UNTIL[base] = time.monotonic() + _MISSING_RPC_TTL_SECONDS
        return None
    except (URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    if not isinstance(payload, dict):
        return None

    profile = payload.get("profile")
    completions = payload.get("completions")
    personal_words = payload.get("personal_words")
    latest_draft = payload.get("latest_draft")
    mistakes = payload.get("mistakes")

    if profile is not None and not isinstance(profile, dict):
        return None
    if not isinstance(completions, list):
        return None
    if not isinstance(personal_words, list):
        return None
    if latest_draft is not None and not isinstance(latest_draft, dict):
        return None
    if not isinstance(mistakes, list):
        return None

    profile_rows = [profile] if isinstance(profile, dict) else []
    dashboard = build_dashboard_progress(
        profile_rows,
        completions,
        fallback_name,
        available=True,
    )
    return TodaySnapshot(
        dashboard=dashboard,
        personal_words=personal_words,
        latest_draft=latest_draft,
        mistakes=mistakes,
    )
