import json

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.utils.translation import gettext, override
from django.utils.cache import patch_vary_headers
from polskiflow.audio_cdn import audio_static_url
from polskiflow.pwa_version import PWA_SHELL_VERSION


PWA_CACHE_VERSION = f"polskiflow-shell-{PWA_SHELL_VERSION}"


def _language(request):
    explicit = request.GET.get("language")
    return explicit if explicit in {"ru", "pl", "en"} else getattr(request, "LANGUAGE_CODE", "ru")


def web_app_manifest(request):
    language = _language(request)
    icon_url = f'{static("polskiflow/favicon.svg")}?shell={PWA_SHELL_VERSION}'
    manifest = {
        "id": "/",
        "name": "LingoFlow",
        "short_name": "LingoFlow",
        "description": "Практика польского языка от A1 до C2",
        "lang": language,
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#F5F4F0",
        "theme_color": "#F5F4F0",
        "icons": [
            {
                "src": icon_url,
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any",
            },
            {
                "src": icon_url,
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "maskable",
            },
        ],
    }
    if settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        manifest["description"] = {
            "ru": "Практика польского A1–C2, испанского, английского и итальянского A1–B2",
            "pl": "Praktyka polskiego A1–C2, hiszpańskiego, angielskiego i włoskiego A1–B2",
            "en": "Polish A1–C2, Spanish, English and Italian A1–B2 practice",
        }.get(language, manifest["description"])
    else:
        with override(language):
            manifest["description"] = gettext(manifest["description"])
    response = HttpResponse(
        json.dumps(manifest, ensure_ascii=False),
        content_type="application/manifest+json",
    )
    response["Cache-Control"] = "private, no-store"
    patch_vary_headers(response, ["Cookie", "Accept-Language"])
    return response


def service_worker(request):
    language = _language(request)
    offline_url = f"/offline/?shell={PWA_SHELL_VERSION}&language={language}"
    public_assets = [
        f'{static("polskiflow/app.css")}?shell={PWA_SHELL_VERSION}',
        f'{static("polskiflow/favicon.svg")}?shell={PWA_SHELL_VERSION}',
        f'{static("polskiflow/i18n.js")}?shell={PWA_SHELL_VERSION}',
        f'{static("polskiflow/audio-session.js")}?shell={PWA_SHELL_VERSION}',
        f'{static("polskiflow/lesson-feedback.js")}?shell={PWA_SHELL_VERSION}',
        f'{static("polskiflow/visible-focus.js")}?shell={PWA_SHELL_VERSION}',
    ]
    prefix = "polskiflow/audio/"
    audio_bases = list(dict.fromkeys((static(prefix), audio_static_url(prefix))))
    audio_worker = f'{static("polskiflow/pwa-audio-worker.js")}?shell={PWA_SHELL_VERSION}'
    source = f'''"use strict";

const CACHE_NAME = {json.dumps(PWA_CACHE_VERSION + '-' + language)};
const OFFLINE_URL = {json.dumps(offline_url)};
// This allowlist contains only public, versioned static assets. User data,
// authenticated HTML, auth/API responses and lesson results are never cached.
const PUBLIC_ASSETS = {json.dumps(public_assets)};
const PRECACHE_URLS = [OFFLINE_URL, ...PUBLIC_ASSETS];
const PUBLIC_AUDIO_PREFIXES = {json.dumps(audio_bases)}.map(path => new URL(path, self.location.origin).href);
importScripts({json.dumps(audio_worker)});

self.addEventListener("install", (event) => {{
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
  );
}});

self.addEventListener("activate", (event) => {{
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key.startsWith("polskiflow-shell-") && key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
}});

self.addEventListener("fetch", (event) => {{
  const request = event.request;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Navigations always go to the network. Their responses may contain private
  // account data, so the worker never writes them to Cache Storage.
  if (request.mode === "navigate") {{
    event.respondWith(fetch(request).catch(() => caches.match(OFFLINE_URL)));
    return;
  }}

  const cacheKey = `${{url.pathname}}${{url.search}}`;
  if (PUBLIC_ASSETS.includes(cacheKey)) {{
    event.respondWith(caches.match(request).then((cached) => cached || fetch(request)));
  }}
}});
'''
    response = HttpResponse(source, content_type="text/javascript; charset=utf-8")
    response["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response["Service-Worker-Allowed"] = "/"
    return response


def offline_shell(request):
    language = _language(request)
    with override(language):
        response = render(request, "offline.html")
    response["Content-Language"] = language
    patch_vary_headers(response, ["Cookie", "Accept-Language"])
    response["Cache-Control"] = "public, max-age=0, must-revalidate"
    return response
