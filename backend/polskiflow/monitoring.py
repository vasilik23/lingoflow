"""Optional Sentry error monitoring with strict PII and header scrubbing."""

from __future__ import annotations

import os
from typing import Any

_SENSITIVE_HEADERS = frozenset({
    "authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "x-supabase-auth",
})


def scrub_event(event: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """Strip credentials, cookies, and personal identifiers before sending to Sentry."""
    request = event.get("request")
    if isinstance(request, dict):
        request.pop("cookies", None)
        request.pop("data", None)
        headers = request.get("headers")
        if isinstance(headers, dict):
            request["headers"] = {
                key: ("[Filtered]" if key.lower() in _SENSITIVE_HEADERS else value)
                for key, value in headers.items()
            }
    user = event.get("user")
    if isinstance(user, dict):
        user.pop("email", None)
        user.pop("ip_address", None)
        user.pop("username", None)
    return event


def init_sentry(
    dsn: str,
    *,
    environment: str = "production",
    release: str = "",
    traces_sample_rate: float = 0.05,
) -> bool:
    """Initialize Sentry Django integration when SENTRY_DSN is configured."""
    clean_dsn = (dsn or "").strip()
    if not clean_dsn:
        return False
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=clean_dsn,
        integrations=[DjangoIntegration()],
        send_default_pii=False,
        traces_sample_rate=max(0.0, min(1.0, float(traces_sample_rate))),
        environment=(environment or "production").strip(),
        release=(release or os.environ.get("APP_RELEASE") or os.environ.get("VERCEL_GIT_COMMIT_SHA", "")).strip() or None,
        before_send=scrub_event,
    )
    return True
