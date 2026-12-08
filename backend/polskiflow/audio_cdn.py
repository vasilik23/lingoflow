"""Optional external CDN base URL (e.g. Cloudflare R2) for static audio assets."""

from django.conf import settings
from django.templatetags.static import static

_AUDIO_PREFIX = "polskiflow/audio/"


def audio_static_url(static_path: str, *, version: str | None = None, query: str | None = None) -> str:
    """Resolve a static audio asset to AUDIO_BASE_URL when configured, else Django static()."""
    clean = static_path.lstrip("/")
    base_url = getattr(settings, "AUDIO_BASE_URL", "").strip().rstrip("/")
    if (
        base_url
        and base_url.startswith(("https://", "http://"))
        and clean.startswith(_AUDIO_PREFIX)
        and ".." not in clean.split("/")
        and "\\" not in clean
    ):
        url = f"{base_url}/{clean}"
    else:
        url = static(clean)

    if version:
        return f"{url}?v={version}"
    if query:
        return f"{url}?{query.lstrip('?')}"
    return url
