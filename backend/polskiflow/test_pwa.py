import json
import subprocess
from pathlib import Path

from django.test import SimpleTestCase
from django.urls import reverse

from polskiflow.pwa_version import PWA_SHELL_VERSION, build_shell_version


class PwaPrototypeTests(SimpleTestCase):
    def test_theme_metadata_follows_saved_preference_and_system_fallback(self):
        result = subprocess.run(
            ['node', str(Path(__file__).with_name('test_shell_theme.cjs'))],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_release_and_asset_changes_invalidate_the_shell(self):
        self.assertEqual(build_shell_version("commit-a"), build_shell_version("commit-a"))
        self.assertNotEqual(build_shell_version("commit-a"), build_shell_version("commit-b"))
        self.assertNotEqual(build_shell_version("", (b"old css",)), build_shell_version("", (b"new css",)))
        self.assertNotEqual(build_shell_version("", (b"ab", b"c")), build_shell_version("", (b"a", b"bc")))
        self.assertRegex(build_shell_version('unsafe"\nvalue'), r"^build-[0-9a-f]{16}$")

    def test_installed_app_description_matches_available_courses_in_every_locale(self):
        for language, spanish in (("ru", "испанского"), ("pl", "hiszpańskiego"), ("en", "Spanish")):
            for open_to_learners in (False, True):
                with self.subTest(language=language, open=open_to_learners), self.settings(
                    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=open_to_learners
                ):
                    response = self.client.get(reverse("web-app-manifest"), {"language": language})
                    manifest = json.loads(response.content)
                    self.assertEqual(manifest["lang"], language)
                    self.assertEqual(spanish in manifest["description"], open_to_learners)
                    self.assertEqual(manifest["id"], "/")
                    self.assertEqual(manifest["start_url"], "/")

    def test_manifest_describes_root_scoped_standalone_app(self):
        response = self.client.get(reverse("web-app-manifest"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        manifest = json.loads(response.content)
        self.assertEqual(manifest["name"], "LingoFlow")
        self.assertEqual(manifest["short_name"], "LingoFlow")
        self.assertEqual(manifest["id"], "/")
        self.assertEqual(manifest["start_url"], "/")
        self.assertEqual(manifest["scope"], "/")
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["background_color"], "#F7F7F9")
        self.assertEqual(manifest["theme_color"], "#F7F7F9")
        self.assertTrue(all(icon["src"].endswith(f"?shell={PWA_SHELL_VERSION}") for icon in manifest["icons"]))
        self.assertEqual({icon["purpose"] for icon in manifest["icons"]}, {"any", "maskable"})
        self.assertTrue(all(icon["type"] == "image/svg+xml" for icon in manifest["icons"]))

    def test_service_worker_is_root_scoped_and_not_http_cached(self):
        response = self.client.get(reverse("service-worker"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/javascript"))
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        self.assertEqual(response["Cache-Control"], "no-cache, no-store, must-revalidate")

    def test_service_worker_only_precaches_public_shell_assets(self):
        source = self.client.get(reverse("service-worker")).content.decode()

        self.assertIn(f'const OFFLINE_URL = "/offline/?shell={PWA_SHELL_VERSION}&language=ru"', source)
        self.assertIn(f'"/static/polskiflow/app.css?shell={PWA_SHELL_VERSION}"', source)
        self.assertIn(f'"/static/polskiflow/favicon.svg?shell={PWA_SHELL_VERSION}"', source)
        self.assertIn('if (request.method !== "GET") return', source)
        self.assertIn('if (request.mode === "navigate")', source)
        self.assertIn("fetch(request).catch(() => caches.match(OFFLINE_URL))", source)
        self.assertNotIn("cache.put(request", source)
        self.assertNotIn('"/api/', source)
        self.assertNotIn('"/login/', source)

    def test_service_worker_activates_new_public_shell_immediately(self):
        source = self.client.get(reverse("service-worker")).content.decode()

        self.assertIn("self.skipWaiting()", source)
        self.assertIn("self.clients.claim()", source)

    def test_base_template_requests_the_versioned_public_assets(self):
        with self.settings(ROOT_URLCONF="polskiflow.urls"):
            response = self.client.get(reverse("login"))

        self.assertContains(response, f"/static/polskiflow/app.css?shell={PWA_SHELL_VERSION}")
        self.assertContains(response, f"/static/polskiflow/favicon.svg?shell={PWA_SHELL_VERSION}")

    def test_service_worker_removes_old_caches(self):
        source = self.client.get(reverse("service-worker")).content.decode()

        self.assertIn("key !== CACHE_NAME", source)
        self.assertIn("caches.delete(key)", source)

    def test_offline_shell_is_public_and_honest_about_sync_boundary(self):
        response = self.client.get(reverse("offline-shell"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Сейчас нет подключения")
        self.assertContains(response, "не сохраняет ответы и прогресс офлайн")
        self.assertNotContains(response, "request.supabase_user")
