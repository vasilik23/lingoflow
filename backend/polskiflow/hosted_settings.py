"""Defensive defaults for managed web deployments, without logging secret values."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

LOCAL_SECRET_KEY = "unsafe-local-development-key"
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+\Z")
_SYSTEM_HOSTS = ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL")


@dataclass(frozen=True)
class HostedSettings:
    secret_key: str = field(repr=False)
    allowed_hosts: tuple[str, ...]
    csrf_trusted_origins: tuple[str, ...]
    production: bool


def _host(raw: str) -> str:
    value = raw.strip().lower().rstrip(".")
    if len(value) > 253 or not _HOST.fullmatch(value) or any(
        len(label) > 63 for label in value.split(".")
    ):
        raise ImproperlyConfigured("Hosted web deployments require exact host names.")
    return value


def _https_origin(raw: str) -> str:
    try:
        parts = urlsplit(raw.strip())
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.password is not None or parts.port is not None
                or parts.path not in ("", "/") or parts.query or parts.fragment):
            raise ValueError
        host = _host(parts.hostname)
    except ValueError as error:
        raise ImproperlyConfigured("Hosted web deployments require exact HTTPS origins.") from error
    return f"https://{host}"


def hosted_settings(
    environ: Mapping[str, str], public_origin: str, callback_origin: str,
    legacy_hosts: frozenset[str],
) -> HostedSettings | None:
    target = environ.get("VERCEL_ENV") or environ.get("VERCEL_TARGET_ENV") or environ.get("DJANGO_ENV")
    if target not in {"development", "preview", "production"} and environ.get("VERCEL") == "1":
        # A hosted process with incomplete platform metadata must not use local defaults.
        target = "production"
    if target not in {"production", "preview"}:
        return None

    secret = environ.get("DJANGO_SECRET_KEY", "")
    if (len(secret.strip()) < 50 or len(set(secret)) < 5
            or secret == LOCAL_SECRET_KEY or secret.startswith("django-insecure-")):
        raise ImproperlyConfigured("Set a non-development DJANGO_SECRET_KEY for hosted deployment.")

    public = _https_origin(public_origin)
    hosts = {_host(urlsplit(public).hostname or "")}
    if callback_origin:
        hosts.add(_host(urlsplit(_https_origin(callback_origin)).hostname or ""))
    hosts.update(_host(host) for host in legacy_hosts if host.strip())
    hosts.update(_host(environ[name]) for name in _SYSTEM_HOSTS if environ.get(name, "").strip())
    hosts.update(_host(host) for host in environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if host.strip())

    # Don't trust unrelated tenant origins. Additional project hosts must be explicit.
    origins = {f"https://{host}" for host in hosts}
    for raw in environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(","):
        if raw.strip():
            origins.add(_https_origin(raw))
    return HostedSettings(secret, tuple(sorted(hosts)), tuple(sorted(origins)), target == "production")
