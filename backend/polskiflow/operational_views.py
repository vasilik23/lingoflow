"""Small, privacy-safe probes for the hosting platform and operators."""

from django.conf import settings
from django.core.cache import cache
from django.db import connections
from django.http import JsonResponse


def health(_request):
    """Liveness probe: the Django process can accept requests."""
    response = JsonResponse({"status": "ok"})
    response["Cache-Control"] = "no-store"
    return response


def readiness(_request):
    """Readiness probe: required production dependencies are usable."""
    database_ready = _database_ready()
    configuration_ready = _configuration_ready()
    cache_ready = _cache_ready()
    checks = {
        "database": "ok" if database_ready else "unavailable",
        "configuration": "ok" if configuration_ready else "unavailable",
    }
    if _redis_cache_configured():
        checks["cache"] = "ok" if cache_ready else "unavailable"
    ready = database_ready and configuration_ready and cache_ready
    response = JsonResponse(
        {
            "status": "ready" if ready else "unavailable",
            "checks": checks,
        },
        status=200 if ready else 503,
    )
    response["Cache-Control"] = "no-store"
    return response


def _database_ready():
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)
    except Exception:  # The probe reports state; middleware records the request ID.
        return False


def _redis_cache_configured():
    backend = settings.CACHES.get("default", {}).get("BACKEND", "")
    return "redis" in backend.lower()


def _cache_ready():
    if not _redis_cache_configured():
        return True
    try:
        cache.get("__ready_probe__")
        return True
    except Exception:
        return False


def _configuration_ready():
    if not (settings.VERCEL or getattr(settings, "HOSTED_BROWSER_POLICY_ENABLED", False)):
        return True
    if not (settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY):
        return False
    db_engine = settings.DATABASES.get("default", {}).get("ENGINE", "")
    if db_engine == "django.db.backends.sqlite3":
        return False
    return True
