"""Read-only checks of the public web entry for the live three-course rollout."""

from html.parser import HTMLParser
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import Request

from polskiflow.domain.synthetic_smoke import (
    MAX_RESPONSE_BYTES,
    SSL_CONTEXT,
    SmokeFailure,
    SmokeResult,
    _validated_base_url,
    urlopen,
)

REQUEST_ID_ALPHABET = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")

# Compare structural attributes, not translated UI text or styling classes.
def _link(href):
    return ("a", "href", href)


def _field(name):
    return ("input", "name", name)


def _registration(next_path, course):
    return (
        f"register-{course}",
        "register/?" + urlencode({"next": next_path}),
        (_field("email"), _field("password"), ("select", "id", "study-language")),
        course,
    )


# Use a public course path with a nested query to catch dropped or double-encoded context.
_RECOVERY_QUERY = urlencode({"next": "/demo/es/?phase=write"})

CHECKS = (
    ("landing", "", (_field("email"), _field("password"), _link("/register/")), None),
    ("demo-pl", "demo/", (_link("/demo/?level=A1&step=exercise"),), None),
    ("demo-en", "demo/en/", (_field("answer"),), None),
    ("demo-es", "demo/es/", (_field("answer"),), None),
    ("demo-it", "demo/it/", (_field("answer"),), None),
    _registration("/", "pl"),
    _registration("/demo/en/", "en"),
    _registration("/demo/es/", "es"),
    _registration("/demo/it/", "it-pilot"),
    ("forgot-password", "forgot-password/", (_field("email"), _link("/login/")), None),
    ("login-course-recovery", f"login/?{_RECOVERY_QUERY}",
     (_link(f"/forgot-password/?{_RECOVERY_QUERY}"),), None),
    ("recovery-return-to-course", f"forgot-password/?{_RECOVERY_QUERY}",
     (_field("email"), _link(f"/login/?{_RECOVERY_QUERY}")), None),
)


class EntryMarkers(HTMLParser):
    def __init__(self):
        super().__init__()
        self.markers = set()
        self.study_course = False
        self.selected = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("href", "id", "name"):
            if key in values:
                self.markers.add((tag, key, values[key]))
        if tag == "select":
            self.study_course = values.get("id") == "study-language"
        elif tag == "option" and self.study_course and "selected" in values:
            self.selected.append(values.get("value"))

    def handle_endtag(self, tag):
        if tag == "select":
            self.study_course = False


def run_web_entry_smoke(base_url, *, timeout=10):
    """Check HTML and first-course selection without submitting any form."""
    base_url = _validated_base_url(base_url)
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not 0 < timeout <= 60:
        raise SmokeFailure("timeout must be between 0 and 60 seconds")
    results = []
    for name, path, markers, course in CHECKS:
        req = Request(urljoin(base_url, path), headers={
            "Accept": "text/html",
            "User-Agent": "LingoFlow-Web-Entry-Smoke/1.0",
        })
        try:
            with urlopen(req, timeout=timeout, context=SSL_CONTEXT) as response:
                if response.status != 200:
                    raise SmokeFailure(f"{name}: HTTP {response.status}")
                headers = response.headers
                if headers.get("Content-Type", "").partition(";")[0].strip().lower() != "text/html":
                    raise SmokeFailure(f"{name}: response is not HTML")
                body = response.read(MAX_RESPONSE_BYTES + 1)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise SmokeFailure(f"{name}: response exceeds 2 MiB")
                parsed = EntryMarkers()
                parsed.feed(body.decode("utf-8"))
                parsed.close()
        except HTTPError as error:
            raise SmokeFailure(f"{name}: HTTP {error.code}") from None
        except (URLError, OSError, HTTPException, UnicodeError):
            raise SmokeFailure(f"{name}: unavailable or invalid HTML") from None
        if not set(markers).issubset(parsed.markers) or (course and parsed.selected != [course]):
            raise SmokeFailure(f"{name}: entry form or course marker missing")
        request_id = headers.get("X-Request-ID", "")
        if not 1 <= len(request_id) <= 128 or not set(request_id) <= REQUEST_ID_ALPHABET:
            raise SmokeFailure(f"{name}: request ID missing or invalid")
        results.append(SmokeResult(name, 200, request_id))
    return tuple(results)
