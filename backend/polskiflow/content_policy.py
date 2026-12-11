"""Non-enforcing browser policy probe for managed LingoFlow web responses."""

from django.conf import settings


REPORT_ONLY_POLICY = "; ".join((
    "default-src 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "form-action 'self'",
    "img-src 'self' data: blob:",
    "media-src 'self' data: blob: https:",
    "connect-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
))


class BrowserContentPolicyMiddleware:
    """Surface console violations before enabling enforcement or data collection."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        content_type = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        if (settings.HOSTED_BROWSER_POLICY_ENABLED
                and not request.path_info.startswith(("/api/", "/static/"))
                and content_type in {"text/html", "application/xhtml+xml"}):
            # No reporting endpoint: do not transmit private URLs or response details.
            response.headers.setdefault("Content-Security-Policy-Report-Only", REPORT_ONLY_POLICY)
        return response
