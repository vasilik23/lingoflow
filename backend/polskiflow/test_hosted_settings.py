import os
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from polskiflow.hosted_settings import LOCAL_SECRET_KEY, hosted_settings

_SECRET = "local-test-fixture-not-a-production-key-0123456789-abcdefghijk"
_PUBLIC = "https://lingoflow.example"
_CALLBACK = "https://learn-legacy.example"
_LEGACY = frozenset({"learn-legacy.example", "alias.example"})


class HostedSettingsTests(SimpleTestCase):
    def config(self, **env):
        return hosted_settings(env, _PUBLIC, _CALLBACK, _LEGACY)

    def test_local_dev_keeps_its_local_mode(self):
        self.assertIsNone(self.config())
        self.assertIsNone(self.config(VERCEL_ENV="development"))

    def test_both_hosted_environments_reject_missing_or_development_key(self):
        for target in ("production", "preview"):
            for key in ("", LOCAL_SECRET_KEY, "django-insecure-" + _SECRET, "x" * 60):
                with self.subTest(target=target):
                    with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_SECRET_KEY"):
                        self.config(VERCEL_ENV=target, DJANGO_SECRET_KEY=key)
        with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_SECRET_KEY"):
            self.config(VERCEL="1")

    def test_production_and_preview_use_exact_deployment_and_legacy_hosts(self):
        for target in ("production", "preview"):
            with self.subTest(target=target):
                result = self.config(VERCEL_ENV=target, DJANGO_SECRET_KEY=_SECRET,
                                     VERCEL_URL="deployment.vercel.app",
                                     VERCEL_PROJECT_PRODUCTION_URL="lingoflow.example",
                                     DJANGO_ALLOWED_HOSTS="added.example")
                self.assertEqual(result.production, target == "production")
                self.assertEqual(set(result.allowed_hosts), {
                    "lingoflow.example", "learn-legacy.example", "alias.example",
                    "deployment.vercel.app", "added.example",
                })
                self.assertEqual(set(result.csrf_trusted_origins), {
                    f"https://{host}" for host in result.allowed_hosts
                })

    def test_wildcard_hosts_and_broad_csrf_origins_are_not_accepted(self):
        for key, value in (("DJANGO_ALLOWED_HOSTS", ".vercel.app"),
                           ("DJANGO_CSRF_TRUSTED_ORIGINS", "https://*.vercel.app")):
            with self.subTest(key=key):
                with self.assertRaises(ImproperlyConfigured):
                    self.config(VERCEL_ENV="production", DJANGO_SECRET_KEY=_SECRET, **{key: value})

    def test_django_hosted_mode_disables_debug_and_insecure_cookie_overrides(self):
        import runpy
        for target in ("production", "preview"):
            with self.subTest(target=target), patch.dict(os.environ, {
                "VERCEL_ENV": target, "DJANGO_SECRET_KEY": _SECRET, "DJANGO_DEBUG": "true",
                "AUTH_COOKIE_SECURE": "false", "DJANGO_SECURE_SSL_REDIRECT": "false",
            }, clear=True):
                value = runpy.run_module("polskiflow.settings", run_name="settings_hosted_test")
                self.assertFalse(value["DEBUG"])
                self.assertTrue(value["AUTH_COOKIE_SECURE"])
                self.assertTrue(value["SESSION_COOKIE_SECURE"])
                self.assertTrue(value["CSRF_COOKIE_SECURE"])
                self.assertTrue(value["SECURE_SSL_REDIRECT"])
                self.assertEqual(value["SECURE_HSTS_SECONDS"], 31_536_000 if target == "production" else 0)
