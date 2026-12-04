from pathlib import Path

from django.test import TestCase
from django.utils.translation import override

from polskiflow.domain.library_audio import audio_url
from polskiflow.domain.reading_glossary_forms import READING_GLOSSARY_FORMS
from polskiflow.learning.models import ReadingText
from polskiflow.learning.templatetags.ui import english_reading
from polskiflow.reading_views import _tokenize

C1_READING_IDS = [f"c1{index}-tekst" for index in range(1, 11)]


class C1ReadingExpansionTests(TestCase):
    def test_all_ten_c1_readings_have_five_paragraphs_and_expanded_length(self):
        readings = {
            text.id: text
            for text in ReadingText.objects.filter(level="C1", is_active=True)
        }
        self.assertEqual(set(readings), set(C1_READING_IDS))

        for text_id in C1_READING_IDS:
            text = readings[text_id]
            with self.subTest(text_id=text_id):
                self.assertEqual(len(text.paragraphs), 5)
                word_count = sum(len(paragraph.split()) for paragraph in text.paragraphs)
                self.assertGreaterEqual(word_count, 150)
                self.assertLessEqual(word_count, 220)
                for paragraph in text.paragraphs:
                    self.assertGreaterEqual(len(paragraph.split()), 25)

    def test_c1_readings_preserve_glossary_links_english_translations_and_audio(self):
        for text_id in C1_READING_IDS:
            text = ReadingText.objects.get(pk=text_id)
            with self.subTest(text_id=text_id):
                tokens = [
                    token
                    for paragraph in _tokenize(text.paragraphs, text.glossary, text_id)
                    for token in paragraph
                    if token.get("translation")
                ]
                matched_surfaces = {token["word"] for token in tokens}
                matched_canonical = {
                    token.get("glossary_word", token["word"]) for token in tokens
                }
                self.assertGreaterEqual(len(matched_canonical), 8)
                for surface, canonical in READING_GLOSSARY_FORMS[text_id].items():
                    self.assertIn(canonical, text.glossary)
                    self.assertIn(surface, matched_surfaces)

                with override("en"):
                    translated = english_reading(text.paragraphs)
                self.assertEqual(len(translated), 5)
                for paragraph in translated:
                    self.assertTrue(paragraph.strip())

                self.assertIsNotNone(
                    audio_url(f"reading-{text_id}", " ".join(text.paragraphs))
                )

    def test_supabase_migration_exists_and_updates_all_ten_c1_readings(self):
        sql_path = (
            Path(__file__).resolve().parents[2]
            / "supabase/migrations/20261204163000_expand_c1_readings.sql"
        )
        self.assertTrue(sql_path.is_file(), f"Missing Supabase migration: {sql_path}")
        sql = sql_path.read_text(encoding="utf-8")
        for text_id in C1_READING_IDS:
            self.assertIn(f"'{text_id}'", sql)
        self.assertIn("UPDATE public.reading_texts", sql)
