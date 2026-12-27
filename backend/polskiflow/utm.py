"""First-party signed UTM attribution across visit, demo, and registration."""

import re

from django.conf import settings
from django.core import signing

UTM_COOKIE = "lingoflow_utm"
UTM_SALT = "lingoflow-utm-v1"
UTM_MAX_AGE = 30 * 24 * 60 * 60
UTM_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term")
_UTM_VALUE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def extract_utm(request) -> dict[str, str]:
    """Return validated UTM parameters from query string, or empty dict."""
    found: dict[str, str] = {}
    for key in UTM_KEYS:
        raw = (request.GET.get(key) or "").strip()
        if raw and _UTM_VALUE.fullmatch(raw):
            found[key] = raw
    return found


def read_utm_cookie(request) -> dict[str, str]:
    """Read signed UTM attribution cookie; return {} when missing or invalid."""
    raw = request.COOKIES.get(UTM_COOKIE)
    if not raw:
        return {}
    try:
        data = signing.loads(raw, salt=UTM_SALT, max_age=UTM_MAX_AGE)
    except signing.BadSignature:
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        key: value
        for key, value in data.items()
        if key in UTM_KEYS and isinstance(value, str) and _UTM_VALUE.fullmatch(value)
    }


def write_utm_cookie(response, utm: dict[str, str]) -> None:
    if not utm:
        return
    response.set_cookie(
        UTM_COOKIE,
        signing.dumps(utm, salt=UTM_SALT),
        max_age=UTM_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=not settings.DEBUG,
    )


def clear_utm_cookie(response) -> None:
    response.delete_cookie(UTM_COOKIE)


def utm_attribution_summary(request) -> dict[str, str]:
    """Return validated UTM attribution merged from cookie and current query."""
    merged = read_utm_cookie(request)
    merged.update(extract_utm(request))
    return merged


class UtmAttributionMiddleware:
    """Persist valid UTM parameters from landing GET requests into a signed cookie."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        utm = extract_utm(request) if request.method in ("GET", "HEAD") else {}
        response = self.get_response(request)
        if utm and getattr(request, "supabase_user", None) is None:
            write_utm_cookie(response, utm)
        return response
