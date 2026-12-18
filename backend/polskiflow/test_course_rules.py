from django.test import SimpleTestCase
from django.utils.translation import override

from polskiflow.domain.course_rules import POLISH_WEB_RULES
from polskiflow.domain.unified_catalog import CatalogError, CourseCatalog
from polskiflow.test_unified_catalog import fixture


class CourseRulesTests(SimpleTestCase):
    def test_existing_package_defaults_are_strict_and_leave_catalog_unchanged(self):
        original = fixture()
        course = CourseCatalog(original)
        self.assertEqual(course.as_dict(), original)
        self.assertEqual(course.rules.voice_locale, "it")
        self.assertTrue(course.rules.accepts_text("  GRAZIE\u00a0  MILLE  ", "grazie mille"))
        self.assertTrue(course.rules.accepts_text("Un caffè, per favore.", "un caffè per favore"))
        self.assertTrue(course.rules.accepts_text("Vorrei un caffè, per favore.", "vorrei un caffè, per favore"))
        self.assertTrue(course.rules.accepts_text("perche\u0301", "perché"))
        self.assertFalse(course.rules.accepts_text("perche", "perché"))
        self.assertFalse(course.rules.accepts_text(" ", ""))

    def test_package_accepts_authored_variants_and_only_configured_marks(self):
        payload = fixture(course_id="es-test", language="es")
        payload["rules"] = {"voice_locale": "es-MX", "ignore_marks": ["acute"]}
        with override("pl"):
            rules = CourseCatalog(payload).rules
        self.assertEqual(rules.voice_locale, "es-MX")
        self.assertTrue(rules.accepts_text("donde", "¿adónde?", "dónde"))
        self.assertFalse(rules.accepts_text("ano", "año"))
        self.assertFalse(rules.accepts_text("pinguino", "pingüino"))
        self.assertFalse(rules.accepts_text("adonde", "¿adónde?"))

    def test_literal_tokenization_preserves_spaces_between_tokens(self):
        payload = fixture()
        payload["rules"] = {"tokenization": "literal"}
        rules = CourseCatalog(payload).rules
        self.assertTrue(rules.accepts_text("  Buon giorno  ", "buon giorno"))
        self.assertFalse(rules.accepts_text("buon  giorno", "buon giorno"))

    def test_polish_web_rules_keep_accents_and_legacy_normalization(self):
        self.assertTrue(POLISH_WEB_RULES.accepts_text("  ŻÓŁTA\u00a0 KARTKA ", "żółta kartka"))
        self.assertFalse(POLISH_WEB_RULES.accepts_text("zolta kartka", "żółta kartka"))
        self.assertFalse(POLISH_WEB_RULES.accepts_text("zolw", "żółw"))

    def test_invalid_settings_are_rejected(self):
        for value in (None, [], {"extra": True}, {"tokenization": []}, {"ignore_marks": ["tilde"]},
                      {"ignore_marks": ["acute", "acute"]}, {"ignore_marks": [[]]},
                      {"voice_locale": "es-ES"}, {"voice_locale": "it<script>"}):
            with self.subTest(value=value), self.assertRaisesRegex(CatalogError, "catalog.rules"):
                payload = fixture()
                payload["rules"] = value
                CourseCatalog(payload)
