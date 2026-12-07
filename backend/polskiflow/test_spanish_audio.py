from datetime import date
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import LESSONS


class SpanishRecordingTests(SimpleTestCase):
    def test_every_lesson_has_two_recordings_of_the_current_dialogue(self):
        manifest = Path(finders.find("polskiflow/audio/spanish/manifest.json"))
        data = json.loads(manifest.read_text())
        for group, suffix in (("dialogues", ""), ("phrases", "-phrase")):
            recordings = data[group]
            self.assertEqual(set(recordings), {lesson.id for lesson in LESSONS})
            for lesson in LESSONS:
                with self.subTest(group=group, lesson=lesson.id):
                    item = recordings[lesson.id]
                    expected_lines = list(lesson.dialogue_es) if group == "dialogues" else [lesson.phrase]
                    self.assertEqual(item["lines"], expected_lines)
                    for speed in ("normal", "slow"):
                        entry = item["clips"][speed]
                        self.assertEqual(entry["file"], f"{lesson.id}{suffix}-{speed}.mp3")
                        content = (manifest.parent / entry["file"]).read_bytes()
                        self.assertGreater(len(content), 1000)
                        self.assertEqual(hashlib.sha256(content).hexdigest(), entry["sha256"])

    @skipUnless(shutil.which("node"), "requires Node")
    def test_playback_does_not_depend_on_device_voices(self):
        result = subprocess.run(
            ["node", str(Path(__file__).with_name("test_spanish_audio.cjs"))],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
class SpanishRecordingViewTests(TestCase):
    def assert_recordings(self, response, lesson_id):
        self.assertContains(response, 'preload="none" playsinline hidden data-spanish-player')
        for speed in ("normal", "slow"):
            self.assertContains(response, f'data-spanish-src="/static/polskiflow/audio/spanish/{lesson_id}-{speed}.mp3?shell=')

    def assert_listen_first(self, response, lesson, transcript_label="Текст диалога"):
        self.assert_recordings(response, lesson.id)
        html = response.content.decode()
        details = '<details class="study-dialogue-transcript">'
        start = html.index(details)
        end = html.index("</details>", start)
        self.assertLess(html.index("data-spanish-player"), start)
        question_start = html.index("<legend>")
        player_start = html.index("data-spanish-player")
        first_choice = html.index('name="answer"')
        self.assertLess(question_start, player_start)
        self.assertLess(player_start, first_choice)
        self.assertLess(end, first_choice)
        self.assertEqual(html.count("data-spanish-player"), 1)
        self.assertIn(f"<summary>{transcript_label}</summary>", html[start:end])
        self.assertEqual(html.count("data-es-line"), 2)
        self.assertEqual(html[start:end].count('lang="es" data-es-line'), 2)
        guide = response.context["labels"]["dialogue_guide"]
        if lesson.level == "A1":
            self.assertIn(guide, html[start:end])
        else:
            self.assertIn(guide, html[:start])
            self.assertNotIn(guide, html[start:end])

    def test_guest_and_each_signed_in_lesson_offer_audio_before_collapsed_transcript(self):
        self.assert_listen_first(self.client.get(reverse("spanish-guest-demo")), LESSONS[0])
        with patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "00000000-0000-4000-8000-000000000001", "audio@example.test", "es",
        )):
            self.client.cookies[ACCESS_COOKIE] = "fixture"
            for lesson in LESSONS:
                with self.subTest(lesson=lesson.id):
                    self.assert_listen_first(self.client.get(reverse(lesson.route)), lesson)
                    if lesson.level == "A2":
                        wrong_start = "1" if lesson.correct_answers[0] == "0" else "0"
                        retry = self.client.post(reverse(lesson.route), {"action": "start", "answer": wrong_start}, follow=True)
                        self.assert_listen_first(retry, lesson)

    def test_guest_transcript_follows_interface_language(self):
        for language, label in (("pl", "Tekst dialogu"), ("en", "Dialogue transcript")):
            with self.subTest(language=language):
                self.client.cookies["django_language"] = language
                self.assert_listen_first(self.client.get(reverse("spanish-guest-demo")), LESSONS[0], label)

    def test_phrase_audio_is_inside_the_reveal_only_after_the_phrase_is_due(self):
        day = date(2026, 12, 4)
        later = date(2026, 12, 5)
        with patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "00000000-0000-4000-8000-000000000001", "audio@example.test", "es",
        )):
            self.client.cookies[ACCESS_COOKIE] = "fixture"
            for lesson in LESSONS:
                with self.subTest(lesson=lesson.id):
                    path = reverse(lesson.route)
                    with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=day):
                        self.client.post(path + "?phase=write", {"action": "finish"})
                        self.client.post(path + "?phase=done", {"action": "save"})
                        self.assertNotContains(self.client.get(path + "?phase=done"), f"{lesson.id}-phrase-normal.mp3")
                    with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=later):
                        screen = self.client.get(path + "?phase=review", follow=True)
                        html = screen.content.decode()
                        start = html.index('<details class="study-answer review-reveal">')
                        end = html.index("</details>", start)
                        answer = html[start:end]
                        for speed in ("normal", "slow"):
                            self.assertIn(f"{lesson.id}-phrase-{speed}.mp3", answer)
                        self.assertNotIn("<details open", answer)
                        self.assertContains(screen, "Прослушать фразу")
                        self.client.post(path + "?phase=done", {"action": "reviewed"})
                        self.assertNotContains(self.client.get(path + "?phase=done"), f"{lesson.id}-phrase-normal.mp3")
