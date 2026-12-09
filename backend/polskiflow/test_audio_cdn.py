from pathlib import Path
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.audio_cdn import audio_static_url
from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.flashcard_audio import flashcard_audio_url
from polskiflow.domain.library_audio import audio_url as library_audio_url
from polskiflow.domain.native_listening import build_native_listening
from polskiflow.spanish_api_views import _audio_urls


class AudioCdnAndKeepaliveTests(TestCase):
    @override_settings(AUDIO_BASE_URL="")
    def test_defaults_to_django_static_when_audio_base_url_is_empty(self):
        self.assertEqual(
            audio_static_url("polskiflow/audio/spanish/cafe-normal.mp3"),
            "/static/polskiflow/audio/spanish/cafe-normal.mp3",
        )
        self.assertEqual(
            audio_static_url("polskiflow/audio/flashcards/a1-pan-00e37ffa.m4a", version="abc123"),
            "/static/polskiflow/audio/flashcards/a1-pan-00e37ffa.m4a?v=abc123",
        )

    @override_settings(AUDIO_BASE_URL="https://audio.example.com/")
    def test_rewrites_audio_assets_to_cdn_base_url_and_blocks_traversal(self):
        self.assertEqual(
            audio_static_url("polskiflow/audio/spanish/cafe-normal.mp3"),
            "https://audio.example.com/polskiflow/audio/spanish/cafe-normal.mp3",
        )
        self.assertEqual(
            audio_static_url("polskiflow/audio/spanish/cafe-normal.mp3", version="123456"),
            "https://audio.example.com/polskiflow/audio/spanish/cafe-normal.mp3?v=123456",
        )
        # Non-audio paths or path traversal stay on Django static()
        self.assertEqual(
            audio_static_url("polskiflow/app.css"),
            "/static/polskiflow/app.css",
        )
        traversal = audio_static_url("polskiflow/audio/../app.css")
        self.assertTrue(traversal.startswith("/static/"))
        self.assertNotIn("audio.example.com", traversal)

        # Flashcards, Spanish API, and native listening all resolve via AUDIO_BASE_URL
        fc_url = flashcard_audio_url("pan")
        self.assertIsNotNone(fc_url)
        self.assertTrue(fc_url.startswith("https://audio.example.com/polskiflow/audio/flashcards/"))

        es_urls = _audio_urls("cafe")
        for url in es_urls.values():
            self.assertTrue(url.startswith("https://audio.example.com/polskiflow/audio/spanish/cafe"))

        exercises = {item["id"]: item for item in build_native_listening()}
        self.assertTrue(
            exercises["travel-dialogue"]["media"]["full"].startswith(
                "https://audio.example.com/polskiflow/audio/practice/"
            )
        )

    @override_settings(
        AUDIO_BASE_URL="https://audio.example.com",
        STUDY_LANGUAGE_SWITCH_ENABLED=True,
        SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    )
    def test_templates_use_audio_base_url_for_spanish_and_listening(self):
        user_pl = SupabaseUser("u-cdn-pl", "cdn-pl@example.com", study_language="pl")
        self.client.cookies[ACCESS_COOKIE] = "token-cdn-pl"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user_pl):
            listening = self.client.get("/listening/")
            self.assertEqual(listening.status_code, 200)
            self.assertContains(
                listening,
                "https://audio.example.com/polskiflow/audio/practice/dialogue-full.m4a?v=",
            )
            self.assertContains(
                listening,
                "https://audio.example.com/polskiflow/audio/tecza.ogg",
            )
            self.assertNotContains(listening, "/static/polskiflow/audio/")

        user = SupabaseUser("u-cdn-es", "cdn@example.com", study_language="es")
        self.client.cookies[ACCESS_COOKIE] = "token-cdn"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            res = self.client.get(reverse("spanish-cafe-pilot"))
            self.assertEqual(res.status_code, 200)
            self.assertContains(
                res,
                'data-spanish-src="https://audio.example.com/polskiflow/audio/spanish/cafe-normal.mp3?shell=',
            )
            reading = self.client.get(reverse("spanish-reading-detail", kwargs={"reading_id": "a1-mercado"}))
            self.assertEqual(reading.status_code, 200)
            self.assertContains(
                reading,
                'data-es-audio-normal="https://audio.example.com/polskiflow/audio/spanish/reading/a1-mercado-normal.mp3?v=',
            )
            self.assertContains(
                reading,
                'data-es-audio-slow="https://audio.example.com/polskiflow/audio/spanish/reading/a1-mercado-slow.mp3?v=',
            )

    def test_keepalive_worker_files_exist(self):
        root = Path(__file__).resolve().parents[2] / "ops/cloudflare-keepalive"
        worker = (root / "worker.js").read_text(encoding="utf-8")
        wrangler = (root / "wrangler.toml.example").read_text(encoding="utf-8")
        self.assertIn("/health/", worker)
        self.assertIn("*/5 * * * *", wrangler)
        self.assertTrue((root / "README.md").is_file())
