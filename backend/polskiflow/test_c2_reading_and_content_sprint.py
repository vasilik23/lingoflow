from pathlib import Path
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils.translation import override

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.library_audio import audio_url
from polskiflow.domain.reading_glossary_forms import READING_GLOSSARY_FORMS
from polskiflow.learning.models import ReadingText
from polskiflow.learning.templatetags.ui import english_reading
from polskiflow.reading_views import _tokenize
from polskiflow.spanish_reading import BY_ID, READINGS

C2_READING_IDS = [f"c2{index}-tekst" for index in range(1, 11)]


class C2ReadingExpansionTests(TestCase):
    def test_all_ten_c2_readings_have_six_paragraphs_and_210_plus_words(self):
        readings = {
            text.id: text
            for text in ReadingText.objects.filter(level="C2", is_active=True)
        }
        self.assertEqual(set(readings), set(C2_READING_IDS))

        for text_id in C2_READING_IDS:
            text = readings[text_id]
            with self.subTest(text_id=text_id):
                self.assertEqual(len(text.paragraphs), 6)
                word_count = sum(len(paragraph.split()) for paragraph in text.paragraphs)
                self.assertGreaterEqual(word_count, 210)
                self.assertLessEqual(word_count, 270)

    def test_c2_readings_preserve_glossary_english_translations_and_audio(self):
        for text_id in C2_READING_IDS:
            text = ReadingText.objects.get(pk=text_id)
            with self.subTest(text_id=text_id):
                tokens = [
                    token
                    for paragraph in _tokenize(text.paragraphs, text.glossary, text_id)
                    for token in paragraph
                    if token.get("translation")
                ]
                matched_surfaces = {token["word"] for token in tokens}
                for surface, canonical in READING_GLOSSARY_FORMS.get(text_id, {}).items():
                    self.assertIn(canonical, text.glossary)
                    self.assertIn(surface, matched_surfaces)

                with override("en"):
                    translated = english_reading(text.paragraphs)
                self.assertEqual(len(translated), 6)
                for paragraph in translated:
                    self.assertTrue(paragraph.strip())

                self.assertIsNotNone(
                    audio_url(f"reading-{text_id}", " ".join(text.paragraphs))
                )

    def test_supabase_migration_exists_and_updates_all_ten_c2_readings(self):
        sql_path = (
            Path(__file__).resolve().parents[2]
            / "supabase/migrations/20261208120000_expand_c2_readings.sql"
        )
        self.assertTrue(sql_path.is_file(), f"Missing Supabase migration: {sql_path}")
        sql = sql_path.read_text(encoding="utf-8")
        for text_id in C2_READING_IDS:
            self.assertIn(f"'{text_id}'", sql)
        self.assertIn("UPDATE public.reading_texts", sql)


class FlashcardAudioAndSpanishA2DepthTests(TestCase):
    def test_flashcard_renders_speech_controls_and_revealed_flag(self):
        user = SupabaseUser(id="u-flash-1", email="flash@example.com", study_language="pl")
        self.client.cookies[ACCESS_COOKIE] = "token-flash"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            res = self.client.get("/lesson/words/")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-flashcard-audio")
            self.assertContains(res, "data-flashcard-speak")
            self.assertContains(res, 'data-revealed="false"')

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_expanded_spanish_a2_reading_library_has_seven_a2_texts(self):
        self.assertEqual(len(READINGS), 15)
        self.assertEqual(sum(reading.level == "A2" for reading in READINGS), 7)
        for reading_id in (
            "a2-consulta-medica", "a2-trabajo-remoto", "a2-cena-amigos", "a2-curso-cocina", "a2-recoger-paquete",
        ):
            with self.subTest(reading_id=reading_id):
                self.assertIn(reading_id, BY_ID)
                item = BY_ID[reading_id]
                self.assertEqual(item.level, "A2")
                self.assertEqual(len(item.questions), 3)
                self.assertGreaterEqual(len(item.glossary), 6)
