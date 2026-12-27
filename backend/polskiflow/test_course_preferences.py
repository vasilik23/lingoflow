import io
import json
from types import SimpleNamespace
from unittest.mock import patch

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from polskiflow import course_preferences_store as store
from polskiflow.package_level import package_course_level, set_package_course_level


def _json_response(payload):
    body = io.BytesIO(json.dumps(payload).encode("utf-8"))
    body.__enter__ = lambda: body
    body.__exit__ = lambda *args: False
    return body


@override_settings(SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon-key")
class CoursePreferencesStoreTests(SimpleTestCase):
    @patch("polskiflow.course_preferences_store.urlopen")
    def test_load_and_save_course_levels(self, mock_urlopen):
        mock_urlopen.return_value = _json_response([
            {"course_id": "en", "level": "B2"},
            {"course_id": "it-pilot", "level": "B1"},
            {"course_id": "bad/id", "level": "A1"},
            {"course_id": "es", "level": "Z9"},
        ])
        levels = store.load_course_levels("token", "user-1")
        self.assertEqual(levels, {"en": "B2", "it-pilot": "B1"})

        mock_urlopen.return_value = _json_response([])
        self.assertTrue(store.save_course_level("token", "user-1", "en", "B2"))
        self.assertFalse(store.save_course_level("token", "user-1", "bad/id", "B2"))
        self.assertFalse(store.save_course_level("token", "user-1", "en", "Z9"))

    @patch("polskiflow.package_level.save_course_level")
    @patch("polskiflow.package_level.load_course_levels")
    def test_package_course_level_falls_back_to_supabase_and_persists_on_write(self, mock_load, mock_save):
        mock_load.return_value = {"en": "B2", "it-pilot": "A2"}
        request = RequestFactory().get("/")
        request.supabase_user = SimpleNamespace(id="user-1")
        request.supabase_access_token = "token"

        self.assertEqual(package_course_level(request, "en"), "B2")
        self.assertEqual(package_course_level(request, "it-pilot"), "A2")
        mock_load.assert_called_once_with("token", "user-1")

        response = HttpResponse("ok")
        set_package_course_level(response, request, "en", "B1")
        mock_save.assert_called_once_with("token", "user-1", "en", "B1")
        self.assertIn("lingoflow_course_level_en", response.cookies)
