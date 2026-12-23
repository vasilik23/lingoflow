import json
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.utils.translation import get_language, override

from polskiflow.content import reading_texts, tasks
from polskiflow.course_catalog_sources import load_existing_catalog
from polskiflow.domain.unified_catalog import CatalogError, CourseCatalog, load_catalog_package
from polskiflow.spanish_interactive import KINDS, interactive_storage_key
from polskiflow.spanish_lessons import LESSONS
from polskiflow.spanish_reading import READINGS, READING_BY_MISSION


def fixture(course_id="it-demo", language="it"):
    title = {"ru": "Кафе", "pl": "Kawiarnia", "en": "Café"}
    return {
        "course_id": course_id, "learning_language": language, "schema_version": 1, "title": title,
        "levels": [{"id": "A1", "topics": [{"id": "cafe", "title": title, "activities": [
            {"activity_id": "cafe", "kind": "lesson", "mode": "quiz", "source_id": "cafe", "title": title,
             "related": ["reading-menu"]},
            {"activity_id": "reading-menu", "kind": "reading", "source_id": "menu", "title": title},
        ]}]}],
    }


class CatalogPackageTests(SimpleTestCase):
    def test_deployed_italian_catalogue_is_checked_like_polish_and_spanish(self):
        italian = load_existing_catalog("it-pilot")
        self.assertEqual(italian.activity("reading-menu")["kind"], "reading")
        self.assertEqual(italian.as_dict()["learning_language"], "it")
        output = StringIO()
        call_command("validate_course_catalog", "--course", "it-pilot", stdout=output)
        self.assertIn("it-pilot: 2 levels, 199 activities", output.getvalue())

    def test_json_roundtrip_and_course_local_activity_lookup(self):
        manifest = fixture()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.json"
            path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            italian = load_catalog_package(path)
            output = StringIO()
            call_command("validate_course_catalog", "--package", str(path), stdout=output)
            self.assertIn("it-demo: 1 levels, 2 activities", output.getvalue())
        spanish = CourseCatalog(fixture("es", "es"))
        self.assertEqual(italian.as_dict(), manifest)
        self.assertEqual(italian.as_dict()["learning_language"], "it")
        self.assertEqual(italian.activity("cafe")["course_id"], "it-demo")
        self.assertEqual(spanish.activity("cafe")["course_id"], "es")
        self.assertEqual(italian.activity("cafe")["level"], "A1")
        self.assertEqual(italian.activity("cafe")["topic_id"], "cafe")
        self.assertIsNone(italian.activity("not-in-catalog"))
        italian.activity("cafe")["related"].clear()
        italian.as_dict()["levels"].clear()
        self.assertEqual(italian.activity("cafe")["related"], ["reading-menu"])

    def test_rejects_bad_schema_references_translations_and_type_specific_fields(self):
        for edits, expected in (
            ({"schema_version": True}, "unsupported version"),
            ({"schema_version": 2}, "unsupported version"),
            ({"learning_language": "not/valid"}, "invalid learning language"),
        ):
            with self.subTest(edits=edits), self.assertRaisesMessage(CatalogError, expected):
                CourseCatalog({**fixture(), **edits})
        for edits, expected in (
            ({"activity_id": "cafe/../"}, "invalid identifier"),
            ({"title": {"ru": "Кафе", "pl": "Kawiarnia"}}, "missing fields"),
            ({"title": {"ru": "Кафе", "pl": "Kawiarnia", "en": " "}}, "translation is required"),
            ({"kind": []}, "unknown activity kind"),
            ({"related": ["cafe"]}, "invalid related activity"),
            ({"related": ["pl-only"]}, "invalid related activity"),
            ({"mode": "not-a-mode"}, "lesson mode is required"),
            ({"audio": {"slow": "polskiflow/audio/a-slow.mp3"}}, "slow requires normal"),
            ({"audio": {"normal": "https://example.test/clip.mp3"}}, "invalid audio variant"),
            ({"audio": {"normal": "polskiflow/audio/../clip.mp3"}}, "invalid audio variant"),
        ):
            with self.subTest(edits=edits), self.assertRaisesMessage(CatalogError, expected):
                manifest = fixture()
                manifest["levels"][0]["topics"][0]["activities"][0].update(edits)
                CourseCatalog(manifest)

    def test_rejects_duplicate_activity_across_levels_and_broken_drill_parent(self):
        manifest = fixture()
        second = deepcopy(manifest["levels"][0])
        second["id"] = "A2"
        manifest["levels"].append(second)
        with self.assertRaisesMessage(CatalogError, "duplicate activity in course"):
            CourseCatalog(manifest)

        manifest = fixture()
        activities = manifest["levels"][0]["topics"][0]["activities"]
        drill = {**activities[1], "activity_id": "gap-01", "kind": "listening_gap", "lesson_id": "reading-menu"}
        activities.append(drill)
        with self.assertRaisesMessage(CatalogError, "listening gap requires normal audio"):
            CourseCatalog(manifest)
        drill["audio"] = {"normal": "polskiflow/audio/example.mp3"}
        with self.assertRaisesMessage(CatalogError, "invalid parent lesson"):
            CourseCatalog(manifest)

    def test_rejects_duplicate_json_fields_and_missing_assets(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.json"
            path.write_text('{"schema_version":1,"schema_version":2}', encoding="utf-8")
            with self.assertRaisesMessage(CatalogError, "duplicate object field"):
                load_catalog_package(path)
            manifest = fixture()
            manifest["levels"][0]["topics"][0]["activities"][0]["audio"] = {
                "normal": "polskiflow/audio/missing-test-clip.mp3",
            }
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesMessage(CommandError, "audio asset not found"):
                call_command("validate_course_catalog", "--package", str(path))


class ExistingCatalogTests(TestCase):
    def test_polish_levels_keep_existing_lessons_and_readings(self):
        with override("en"):
            catalog = load_existing_catalog("pl")
            self.assertEqual(get_language(), "en")
        self.assertEqual([level["id"] for level in catalog.as_dict()["levels"]], ["A1", "A2", "B1", "B2", "C1", "C2"])
        for task in tasks():
            activity = catalog.activity(task["id"])
            self.assertEqual((activity["source_id"], activity["level"], activity["mode"]),
                             (task["id"], task["level"], task["kind"]))
        for text in reading_texts():
            activity = catalog.activity(f"reading-{text['id']}")
            self.assertEqual((activity["source_id"], activity["level"]), (text["id"], text["level"]))
            self.assertIn("normal", activity["audio"])
        self.assertIsNone(catalog.activity("cafe"))
        call_command("validate_course_catalog", "--course", "pl", stdout=StringIO())

    def test_spanish_levels_keep_existing_lessons_drills_and_readings(self):
        catalog = load_existing_catalog("es")
        self.assertEqual([level["id"] for level in catalog.as_dict()["levels"]], ["A1", "A2", "B1", "B2"])
        for lesson in LESSONS:
            activity = catalog.activity(lesson.id)
            self.assertEqual((activity["source_id"], activity["level"]), (lesson.id, lesson.level))
            self.assertEqual(set(activity["audio"]), {"normal", "slow", "phrase_normal", "phrase_slow"})
            if lesson.id in READING_BY_MISSION:
                self.assertIn(f"reading-{READING_BY_MISSION[lesson.id]}", activity["related"])
            for kind, _, context in KINDS:
                if context(lesson):
                    drill_id = interactive_storage_key(lesson.id, kind)
                    drill = catalog.activity(drill_id)
                    self.assertIn(drill_id, activity["related"])
                    self.assertEqual((drill["lesson_id"], drill["kind"], drill["source_id"]),
                                     (lesson.id, kind, drill_id))
        for text in READINGS:
            self.assertEqual(set(catalog.activity(f"reading-{text.id}")["audio"]), {"normal", "slow"})
        self.assertIsNone(load_existing_catalog("it"))
        call_command("validate_course_catalog", "--course", "es", stdout=StringIO())
