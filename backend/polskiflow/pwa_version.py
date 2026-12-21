"""A shared, deterministic version for the public PWA shell."""

import hashlib
import os
from pathlib import Path

from django.conf import settings


def build_shell_version(release_id: str, assets: tuple[bytes, ...] = ()) -> str:
    digest = hashlib.sha256()
    if release_id:
        digest.update(b"release\0" + release_id.encode())
    else:
        for asset in assets:
            digest.update(len(asset).to_bytes(8, "big"))
            digest.update(asset)
    return "build-" + digest.hexdigest()[:16]


def current_shell_version() -> str:
    release_id = os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("VERCEL_DEPLOYMENT_ID", "")
    if release_id:
        return build_shell_version(release_id)
    backend = Path(__file__).resolve().parent.parent
    assets = (
        "polskiflow/learning/static/polskiflow/browser-reminders.js",
        "polskiflow/learning/static/polskiflow/visible-focus.js",
        "polskiflow/learning/static/polskiflow/lesson-feedback.js",
        "polskiflow/learning/static/polskiflow/lesson-partial.js",
        "polskiflow/learning/static/polskiflow/ai-writing.js",
        "polskiflow/learning/static/polskiflow/b1-exam-writing.js",
        "polskiflow/learning/static/polskiflow/b1-run-review.js",
        "templates/base.html", "templates/offline.html", "polskiflow/pwa_views.py",
        "polskiflow/learning/static/polskiflow/pwa-audio-worker.js",
        "polskiflow/learning/static/polskiflow/app.css",
        "polskiflow/learning/static/polskiflow/favicon.svg",
        "polskiflow/learning/static/polskiflow/i18n.js",
        "polskiflow/learning/static/polskiflow/audio-session.js",
        "polskiflow/learning/static/polskiflow/spanish-mission.js",
        "polskiflow/learning/static/polskiflow/spanish-phrase-builder.js",
        "polskiflow/learning/static/polskiflow/spanish-listening-gap.js",
        "polskiflow/learning/static/polskiflow/spanish-roleplay.js",
        "polskiflow/learning/static/polskiflow/audio/spanish/manifest.json",
        "polskiflow/learning/static/polskiflow/i18n-pl.js",
        "locale/pl/LC_MESSAGES/django.mo",
        "polskiflow/learning/static/polskiflow/i18n-en.js",
        "polskiflow/learning/static/polskiflow/i18n-runtime-pl.js",
        "polskiflow/learning/static/polskiflow/i18n-runtime-en.js",
        "locale/en/LC_MESSAGES/django.mo",
    )
    return build_shell_version("", tuple((backend / path).read_bytes() for path in assets))


PWA_SHELL_VERSION = current_shell_version()


def pwa_shell_context(_request):
    return {
        "pwa_shell_version": PWA_SHELL_VERSION,
        "public_app_origin": settings.PUBLIC_APP_ORIGIN.rstrip("/"),
    }
