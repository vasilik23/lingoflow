"""Minimal settings for the incremental Django migration."""

import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from polskiflow.hosted_settings import LOCAL_SECRET_KEY, hosted_settings

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", LOCAL_SECRET_KEY)
DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() == "true"
ALLOWED_HOSTS = [host for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,.vercel.app").split(",") if host]

PUBLIC_APP_ORIGIN = os.environ.get("PUBLIC_APP_ORIGIN", "https://lingoflow-learn.vercel.app").rstrip("/")
LEGACY_APP_HOSTS = frozenset(os.environ.get(
    "LEGACY_APP_HOSTS",
    "polish-learn.vercel.app,polskiflow-python.vercel.app,polskiflow-python-vasili-s-projects1.vercel.app,polskiflow-python-git-main-vasili-s-projects1.vercel.app",
).split(","))
AUTH_EMAIL_CALLBACK_ORIGIN = os.environ.get("AUTH_EMAIL_CALLBACK_ORIGIN", "https://polish-learn.vercel.app").rstrip("/")

_hosted = hosted_settings(os.environ, PUBLIC_APP_ORIGIN, AUTH_EMAIL_CALLBACK_ORIGIN, LEGACY_APP_HOSTS)
HOSTED_BROWSER_POLICY_ENABLED = _hosted is not None
if _hosted:
    SECRET_KEY = _hosted.secret_key
    DEBUG = False
    ALLOWED_HOSTS = list(_hosted.allowed_hosts)


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "polskiflow.learning",
]

MIDDLEWARE = [
    "polskiflow.canonical_host.CanonicalHostMiddleware",
    "polskiflow.auth_cache.PrivateWebCacheMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "polskiflow.content_policy.BrowserContentPolicyMiddleware",
    "polskiflow.request_id.RequestIdMiddleware",
    "polskiflow.beta_metrics.BetaMetricsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "polskiflow.locale_middleware.InterfaceLocaleMiddleware",
    "polskiflow.utm.UtmAttributionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "polskiflow.ai_speaking.SpeechUploadMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "polskiflow.auth.SupabaseAuthMiddleware",
    "polskiflow.study_mode.StudyModeMiddleware",
]
ROOT_URLCONF = "polskiflow.urls"
# Enable after checkpoint receipt migration; remove the server writer key to pause new writes.
CHECKPOINT_ACCOUNT_SYNC_ENABLED = os.environ.get("CHECKPOINT_ACCOUNT_SYNC_ENABLED", "false").lower() == "true"
SUPABASE_CHECKPOINT_WRITE_KEY = os.environ.get("SUPABASE_CHECKPOINT_WRITE_KEY", "")
STUDY_ACCOUNT_SYNC_ENABLED = (
    os.environ.get("STUDY_ACCOUNT_SYNC_ENABLED", "false").lower() == "true"
)
# Public opt-in is explicit; with the flag off only the configured owner may enter.
ITALIAN_PILOT_OWNER_ID = os.environ.get("ITALIAN_PILOT_OWNER_ID", "")
ITALIAN_PILOT_OPEN_TO_LEARNERS = os.environ.get("ITALIAN_PILOT_OPEN_TO_LEARNERS", "false").strip().lower() == "true"
# Enable only after the backwards-compatible review RPC migration is applied.
FSRS_SCHEDULER_ENABLED = os.environ.get("FSRS_SCHEDULER_ENABLED", "true").lower() == "true"
SPANISH_SPACED_REVIEW_ENABLED = (
    os.environ.get("SPANISH_SPACED_REVIEW_ENABLED", "false").lower() == "true"
)
STUDY_LANGUAGE_SWITCH_ENABLED = (
    os.environ.get("STUDY_LANGUAGE_SWITCH_ENABLED", "false").lower() == "true"
)
SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS = (
    os.environ.get("SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS", "false").lower() == "true"
)
SPANISH_CAFE_PILOT_ENABLED = (
    os.environ.get("SPANISH_CAFE_PILOT_ENABLED", "false").lower() == "true"
    and os.environ.get("VERCEL_ENV") != "production"
    and os.environ.get("DJANGO_ENV") != "production"
)
SPANISH_CAFE_PILOT_USERS = frozenset(
    value.strip()
    for value in os.environ.get("SPANISH_CAFE_PILOT_USERS", "").split(",")
    if value.strip()
)
TRUST_X_FORWARDED_FOR = os.environ.get("TRUST_X_FORWARDED_FOR", "false").lower() == "true"
BETA_METRICS_ENABLED = os.environ.get("BETA_METRICS_ENABLED", "false").lower() == "true"
BETA_METRICS_SERVICE_KEY = os.environ.get("BETA_METRICS_SERVICE_KEY", "")
BETA_METRICS_RELEASE = os.environ.get("APP_RELEASE") or os.environ.get("VERCEL_GIT_COMMIT_SHA", "")
LEARNING_FUNNEL_ENABLED = os.environ.get("LEARNING_FUNNEL_ENABLED", "false").lower() == "true"
LEARNING_FUNNEL_SERVICE_KEY = os.environ.get("LEARNING_FUNNEL_SERVICE_KEY", "")
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "polskiflow.study_mode.study_mode_context",
                "django.template.context_processors.i18n",
                "polskiflow.pwa_version.pwa_shell_context",
                "polskiflow.browser_reminders.reminder_context",
                "polskiflow.learning_funnel.context",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "polskiflow.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

if database_url := os.environ.get("DATABASE_URL"):
    parsed_database_url = urlparse(database_url)
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed_database_url.path.lstrip("/")),
        "USER": unquote(parsed_database_url.username or ""),
        "PASSWORD": unquote(parsed_database_url.password or ""),
        "HOST": parsed_database_url.hostname or "",
        "PORT": parsed_database_url.port or 5432,
        "CONN_MAX_AGE": int(os.environ.get("DATABASE_CONN_MAX_AGE", "0")),
        "OPTIONS": {"sslmode": "require", "prepare_threshold": None},
    }

if redis_url := os.environ.get("REDIS_URL", "").strip():
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": redis_url,
        }
    }

try:
    import whitenoise  # noqa: F401
except ImportError:
    pass
else:
    _sec_idx = MIDDLEWARE.index("django.middleware.security.SecurityMiddleware")
    MIDDLEWARE.insert(_sec_idx + 1, "whitenoise.middleware.WhiteNoiseMiddleware")
    if not DEBUG and os.environ.get("VERCEL", "") != "1":
        STORAGES = {
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": {
                "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
            },
        }

LANGUAGE_CODE = "ru"
LANGUAGES = [("ru", "Русский"), ("pl", "Polski"), ("en", "English")]
INTERFACE_LANGUAGE_FALLBACK = "en"
TEST_RUNNER = "polskiflow.testing.SourceLanguageTestRunner"
LOCALE_PATHS = [BASE_DIR / "locale"]
LANGUAGE_COOKIE_AGE = 365 * 24 * 60 * 60
LANGUAGE_COOKIE_HTTPONLY = True
LANGUAGE_COOKIE_SAMESITE = "Lax"
LANGUAGE_COOKIE_SECURE = not DEBUG
TIME_ZONE = os.environ.get("APP_TIME_ZONE", "Europe/Warsaw")
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DATABASE_ROUTERS = ["polskiflow.learning.router.SupabaseSchemaRouter"]

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")
SUPABASE_JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")
SUPABASE_JWKS_ENABLED = os.environ.get("SUPABASE_JWKS_ENABLED", "true").lower() == "true"
SUPABASE_JWKS_CACHE_TTL = int(os.environ.get("SUPABASE_JWKS_CACHE_TTL", "3600"))
SUPABASE_JWKS_TIMEOUT = float(os.environ.get("SUPABASE_JWKS_TIMEOUT", "3"))
TODAY_SNAPSHOT_RPC_ENABLED = os.environ.get("TODAY_SNAPSHOT_RPC_ENABLED", "true").lower() == "true"
SUPABASE_AUTH_USER_CACHE_TTL = int(os.environ.get("SUPABASE_AUTH_USER_CACHE_TTL", "60"))
SUPABASE_AUTH_TIMEOUT = float(os.environ.get("SUPABASE_AUTH_TIMEOUT", "5"))
# Enable only after the compatible Supabase migration has been verified.
ACCOUNT_ACTIVITY_ENABLED = os.environ.get("ACCOUNT_ACTIVITY_ENABLED", "false").lower() == "true"
SUPABASE_AUTH_NETWORK_ATTEMPTS = int(
    os.environ.get("SUPABASE_AUTH_NETWORK_ATTEMPTS", "3")
)
SUPABASE_AUTH_RETRY_BACKOFF = float(
    os.environ.get("SUPABASE_AUTH_RETRY_BACKOFF", "0.2")
)
VERCEL = os.environ.get("VERCEL", "") == "1"
REQUEST_SLOW_THRESHOLD_MS = int(os.environ.get("REQUEST_SLOW_THRESHOLD_MS", "1500"))
AUTH_FORM_RATE_LIMITS = {
    "login": (int(os.environ.get("AUTH_LOGIN_ATTEMPTS", "10")), 15 * 60),
    "register": (int(os.environ.get("AUTH_REGISTER_ATTEMPTS", "5")), 60 * 60),
    "forgot": (int(os.environ.get("AUTH_RECOVERY_ATTEMPTS", "5")), 60 * 60),
    "resend": (int(os.environ.get("AUTH_RESEND_ATTEMPTS", "5")), 60 * 60),
    "delete": (int(os.environ.get("AUTH_DELETE_ATTEMPTS", "5")), 60 * 60),
}
API_MUTATION_RATE_LIMITS = {
    "answer": (int(os.environ.get("API_ANSWER_ATTEMPTS", "180")), 60),
    "profile": (int(os.environ.get("API_PROFILE_ATTEMPTS", "30")), 60),
    "sm2": (int(os.environ.get("API_SM2_ATTEMPTS", "180")), 60),
    "dictionary": (int(os.environ.get("API_DICTIONARY_ATTEMPTS", "90")), 60),
    "bookmark": (int(os.environ.get("API_BOOKMARK_ATTEMPTS", "90")), 60),
    "draft": (int(os.environ.get("API_DRAFT_ATTEMPTS", "180")), 60),
    "result": (int(os.environ.get("API_RESULT_ATTEMPTS", "120")), 60),
    "feedback": (int(os.environ.get("API_FEEDBACK_ATTEMPTS", "20")), 60),
    "account": (int(os.environ.get("API_ACCOUNT_ATTEMPTS", "5")), 60 * 60),
}
AUTH_COOKIE_SECURE = os.environ.get("AUTH_COOKIE_SECURE", str(not DEBUG)).lower() == "true"
CSRF_COOKIE_SECURE = AUTH_COOKIE_SECURE
SESSION_COOKIE_SECURE = AUTH_COOKIE_SECURE
CSRF_TRUSTED_ORIGINS = [
    origin
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", "https://*.vercel.app"
    ).split(",")
    if origin
]
SECURE_SSL_REDIRECT = os.environ.get(
    "DJANGO_SECURE_SSL_REDIRECT", str(not DEBUG)
).lower() == "true"
SECURE_REDIRECT_EXEMPT = [r"^health/$", r"^ready/$"]
if _hosted:
    AUTH_COOKIE_SECURE = CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE = True
    CSRF_TRUSTED_ORIGINS = list(_hosted.csrf_trusted_origins)
    SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "0"))
if _hosted and _hosted.production:
    SECURE_HSTS_SECONDS = max(31_536_000, SECURE_HSTS_SECONDS)

SECURE_HSTS_INCLUDE_SUBDOMAINS = os.environ.get(
    "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", "false"
).lower() == "true"
SECURE_HSTS_PRELOAD = os.environ.get(
    "DJANGO_SECURE_HSTS_PRELOAD", "false"
).lower() == "true"
X_FRAME_OPTIONS = "DENY"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        "polskiflow.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

# Explicit opt-in pilot. Configure the key only in server environment variables.
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_WRITING_ENABLED = os.environ.get("GROQ_WRITING_ENABLED", "false").lower() == "true"
GROQ_WRITING_MODEL = os.environ.get("GROQ_WRITING_MODEL", "openai/gpt-oss-120b")
AUDIO_BASE_URL = os.environ.get("AUDIO_BASE_URL", "").strip().rstrip("/")

# Disabled until the owner verifies provider data controls and live quality.
GROQ_SPEAKING_ENABLED = os.environ.get("GROQ_SPEAKING_ENABLED", "false").lower() == "true"
GROQ_TRANSCRIPTION_MODEL = os.environ.get("GROQ_TRANSCRIPTION_MODEL", "whisper-large-v3-turbo")

SENTRY_DSN = os.environ.get("SENTRY_DSN", "").strip()
SENTRY_ENVIRONMENT = os.environ.get(
    "SENTRY_ENVIRONMENT",
    os.environ.get("DJANGO_ENV") or ("production" if (VERCEL or _hosted) else "local"),
).strip()
SENTRY_TRACES_SAMPLE_RATE = float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0.05"))
if SENTRY_DSN:
    from polskiflow.monitoring import init_sentry

    init_sentry(
        SENTRY_DSN,
        environment=SENTRY_ENVIRONMENT,
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
    )

BILLING_ENABLED = os.environ.get("BILLING_ENABLED", "false").lower() == "true"
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "").strip()
STRIPE_PRICE_ID_PRO = os.environ.get("STRIPE_PRICE_ID_PRO", "").strip()
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
PRO_MONTHLY_PRICE_EUR = os.environ.get("PRO_MONTHLY_PRICE_EUR", "€7 / мес").strip()
ENGLISH_COURSE_ENABLED = os.environ.get("ENGLISH_COURSE_ENABLED", "true").lower() == "true"
