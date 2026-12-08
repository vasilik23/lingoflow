from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from django.test import TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.flashcard_audio import flashcard_audio_url, manifest
from polskiflow.domain.native_listening import EXTRA_LISTENING_EXERCISES, build_native_listening
from polskiflow.learning.models import Flashcard, Lesson


class FlashcardAndExtraListeningAudioTests(TestCase):
    def test_all_a1_flashcards_have_valid_piper_audio_clips(self):
        root = Path(__file__).parent / "learning/static"
        clips = manifest()
        self.assertGreaterEqual(len(clips), 160)

        a1_lessons = list(Lesson.objects.filter(topic__course__level="A1", is_active=True))
        a1_words = sorted(
            set(
                Flashcard.objects.filter(
                    lesson_links__lesson__in=a1_lessons, is_active=True
                ).values_list("polish", flat=True)
            )
        )
        for word in a1_words:
            with self.subTest(word=word):
                url = flashcard_audio_url(word)
                self.assertIsNotNone(url)
                self.assertIn(".m4a?v=", url)

        for clip in clips.values():
            data = (root / clip["path"]).read_bytes()
            self.assertEqual(sha256(data).hexdigest(), clip["sha256"])
            self.assertIn(b"ftyp", data[:16])
            self.assertGreater(clip["duration_seconds"], 0.1)

    def test_a1_flashcard_lesson_passes_piper_audio_url_to_template(self):
        user = SupabaseUser(id="u-a1-audio", email="a1@example.com", study_language="pl")
        self.client.cookies[ACCESS_COOKIE] = "token-a1"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            res = self.client.get("/lesson/words/")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, 'data-audio-url="/static/polskiflow/audio/flashcards/')

    def test_all_six_extra_listening_exercises_expose_piper_media_in_api_and_web(self):
        exercises = {item["id"]: item for item in build_native_listening()}
        for ex_id, _ in EXTRA_LISTENING_EXERCISES:
            with self.subTest(exercise=ex_id):
                self.assertIn(ex_id, exercises)
                media = exercises[ex_id].get("media") or {}
                self.assertIn("full", media)
                self.assertIn(f"{ex_id}-full.m4a?v=", media["full"])

        user = SupabaseUser(id="u-c1-audio", email="c1@example.com", study_language="pl")
        self.client.cookies[ACCESS_COOKIE] = "token-c1"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            res = self.client.get("/listening/")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "c1-energy-transition-debate-full.m4a?v=")
            self.assertContains(res, "c2-editorial-ethics-panel-full.m4a?v=")
