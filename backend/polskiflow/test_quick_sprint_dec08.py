"""Regression tests for Dec 8 quick sprint: B2 speaking, C1-C2 speech player, demo cache, deferred audio-session."""

from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.interaction_scenarios import SPEAKING_SCENARIOS
from polskiflow.public_demo_store import load_demo_lesson


class QuickSprintDec08Tests(TestCase):
    def setUp(self):
        self.user = SupabaseUser("u-sprint", "sprint@example.com")
        self.client.cookies[ACCESS_COOKIE] = "valid-cookie"
        patcher = patch("polskiflow.auth.authenticate_access_token", return_value=self.user)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_b2_speaking_scenarios_exist_in_web_and_api(self):
        b2_items = [s for s in SPEAKING_SCENARIOS if s.level == "B2"]
        self.assertGreaterEqual(len(b2_items), 2)

        web = self.client.get("/interaction/?level=B2")
        self.assertEqual(web.status_code, 200)
        self.assertContains(web, "Argumentacja w sprawie pracy hybrydowej")
        self.assertContains(web, "Rzeczowa reklamacja usługi")

        api = self.client.get("/api/v1/interaction/?level=B2", HTTP_AUTHORIZATION="Bearer valid-cookie")
        self.assertEqual(api.status_code, 200)
        self.assertGreaterEqual(api.json()["data"]["speaking_scenario_count"], 2)

    def test_c1_c2_listening_sections_include_speech_player_controls(self):
        resp = self.client.get("/listening/?level=C1")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'data-speech-player data-lines-id="c1-listening-lines"')
        self.assertContains(resp, 'data-speech-player data-lines-id="c2-listening-lines"')

    def test_base_template_defers_audio_session_script(self):
        resp = self.client.get("/listening/")
        self.assertEqual(resp.status_code, 200)
        self.assertRegex(resp.content.decode("utf-8"), r'audio-session\.js\?shell=[^"]+"\s+defer>')

    def test_load_demo_lesson_uses_cache_when_enabled(self):
        cache.clear()
        self.addCleanup(cache.clear)
        with patch("polskiflow.content._cache_disabled", return_value=False):
            first = load_demo_lesson("A2")
            self.assertIsNotNone(first)
            with self.assertNumQueries(0):
                second = load_demo_lesson("A2")
            self.assertEqual(second["id"], first["id"])
