from datetime import date
from io import BytesIO
import json
from types import SimpleNamespace
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.checkpoint_store import load_checkpoint_completions, save_checkpoint_completion
from polskiflow.privacy_export_store import load_privacy_export

DAY = date(2026, 12, 10)
CONFIG = {
    "CHECKPOINT_ACCOUNT_SYNC_ENABLED": True,
    "SUPABASE_URL": "https://example.supabase.co",
    "SUPABASE_ANON_KEY": "fixture",
    "SUPABASE_CHECKPOINT_WRITE_KEY": "sb_secret_fixture_only",
}


@override_settings(**CONFIG)
class CheckpointStoreTests(SimpleTestCase):
    def request(self):
        return SimpleNamespace(supabase_access_token="token", supabase_user=SimpleNamespace(id="owner"))

    @patch("polskiflow.checkpoint_store.supabase_urlopen")
    def test_write_only_server_and_confirm_with_owner_token_after_timeout(self, fetch):
        row = dict(user_id="owner", course_id="es", level="A1", unit_id="cafe", completed_on="2026-12-09")
        fetch.side_effect = [URLError("lost confirmation"), BytesIO(json.dumps([row]).encode())]
        saved = save_checkpoint_completion(self.request(), "es", "A1", "cafe", DAY)
        self.assertEqual(saved, date(2026, 12, 9))
        write, verify = [call.args[0] for call in fetch.call_args_list]
        self.assertEqual((write.method, verify.method), ("POST", "GET"))
        self.assertEqual(write.get_header("Apikey"), "sb_secret_fixture_only")
        self.assertIsNone(write.get_header("Authorization"))
        self.assertIn("ignore-duplicates", write.get_header("Prefer"))
        self.assertEqual(json.loads(write.data), {**row, "completed_on": DAY.isoformat()})
        self.assertEqual(verify.get_header("Authorization"), "Bearer token")
        self.assertEqual(verify.get_header("Apikey"), "fixture")
        self.assertEqual(parse_qs(urlsplit(verify.full_url).query)["unit_id"], ["eq.cafe"])

    @patch("polskiflow.checkpoint_store.supabase_urlopen")
    def test_no_ack_when_no_owned_row_or_on_invalid_reference(self, fetch):
        for row in (
            dict(user_id="other", course_id="es", level="A1", unit_id="cafe", completed_on=DAY.isoformat()),
            dict(user_id="owner", course_id="pl", level="A1", unit_id="cafe", completed_on=DAY.isoformat()),
            dict(user_id="owner", course_id="es", level="A1", unit_id="other", completed_on=DAY.isoformat()),
            dict(user_id="owner", course_id="es", level="A1", unit_id="cafe", completed_on="2026-02-31"),
        ):
            with self.subTest(row=row):
                fetch.side_effect = [BytesIO(), BytesIO(json.dumps([row]).encode())]
                self.assertIsNone(save_checkpoint_completion(self.request(), "es", "A1", "cafe", DAY))
        fetch.reset_mock()
        self.assertIsNone(save_checkpoint_completion(self.request(), "es", "C2", "cafe", DAY))
        fetch.assert_not_called()

    @patch("polskiflow.checkpoint_store.supabase_urlopen", return_value=BytesIO(b"[]"))
    def test_request_reads_once_for_each_course_and_distinguishes_empty_from_failure(self, fetch):
        req = self.request()
        self.assertEqual(load_checkpoint_completions(req, "es"), {})
        self.assertEqual(load_checkpoint_completions(req, "es"), {})
        fetch.assert_called_once()
        fetch.side_effect = URLError("temporary")
        self.assertIsNone(load_checkpoint_completions(req, "pl"))
        self.assertEqual(fetch.call_count, 2)

    @override_settings(SUPABASE_CHECKPOINT_WRITE_KEY="")
    @patch("polskiflow.checkpoint_store.supabase_urlopen", return_value=BytesIO(b"[]"))
    def test_missing_writer_never_sends_a_mutation(self, fetch):
        self.assertIsNone(save_checkpoint_completion(self.request(), "es", "A1", "cafe", DAY))
        fetch.assert_called_once()
        self.assertEqual(fetch.call_args.args[0].method, "GET")

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_export_contains_checkpoint_completions_with_an_owner_filter(self, fetch):
        fetch.side_effect = lambda request, **kwargs: BytesIO(
            json.dumps([{"course_id": "es", "level": "A1", "unit_id": "cafe", "completed_on": DAY.isoformat()}]).encode()
            if "checkpoint_completions?" in request.full_url and "offset=0" in request.full_url else b"[]"
        )
        result = load_privacy_export("token", "owner")
        self.assertTrue(result.available)
        self.assertEqual(result.datasets["checkpoint_completions"][0]["completed_on"], DAY.isoformat())
        query = parse_qs(urlsplit(fetch.call_args.args[0].full_url).query)
        self.assertEqual(query["user_id"], ["eq.owner"])
        self.assertNotIn("user_id", query["select"][0])


@override_settings(**CONFIG, STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
class CheckpointSyncTests(TestCase):
    bearer = {"HTTP_AUTHORIZATION": "Bearer fixture"}
    unit = "introductions"

    def setUp(self):
        auth = patch("polskiflow.auth.authenticate_access_token")
        self.auth = auth.start()
        self.addCleanup(auth.stop)
        self.learner()
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        self.path = reverse("unit-checkpoint", args=("es", "a1", self.unit))
        self.api = f"/api/v1/courses/es/checkpoints/A1/{self.unit}/"
        self.list = "/api/v1/courses/es/checkpoints/?level=A1"

    def learner(self, owner="owner-a", course="es"):
        self.auth.return_value = SupabaseUser(owner, "learner@example.test", study_language=course, spanish_level="A1")

    def answers(self, path=None):
        page = self.client.get(path or self.path)
        return {q["key"]: q["correct"] for q in page.context["questions"]}

    def complete_native(self, answers):
        detail = self.client.get(self.api, **self.bearer).json()["data"]
        return self.client.post(self.api, {"version": detail["version"], "answers": answers},
                                content_type="application/json", **self.bearer).json()["data"]

    @patch("polskiflow.checkpoint_store._rows")
    @patch("polskiflow.checkpoint_store.save_checkpoint_completion")
    def test_web_native_web_share_first_confirmed_badge_and_not_other_learner(self, save, rows):
        badges = {}
        def finish(req, course, level, unit, today):
            return badges.setdefault((req.supabase_user.id, course), {}).setdefault((level, unit), DAY)
        save.side_effect = finish
        rows.side_effect = lambda token, owner, course, **_: badges.get((owner, course), {})
        answers = self.answers()
        web = self.client.post(self.path, answers)
        self.assertContains(web, 'data-checkpoint-sync="saved"')
        self.client.cookies.pop("sessionid", None)
        get_item = lambda: self.client.get(self.list, **self.bearer).json()["data"]["checkpoints"][0]
        self.assertEqual(get_item()["completed_on"], DAY.isoformat())
        self.learner("owner-b")
        self.assertIsNone(get_item()["completed_on"])
        self.assertNotContains(self.client.get("/learn/?level=A1"), "data-unit-mastered")
        native = self.complete_native(answers)
        self.assertEqual((native["completion_status"], native["completed_on"]), ("saved", DAY.isoformat()))
        self.assertContains(self.client.get("/learn/?level=A1"), "data-unit-mastered", count=1)
        self.assertFalse(any(key.startswith("unit-checkpoints:") for key in self.client.session.keys()))

    @patch("polskiflow.checkpoint_store._rows", return_value=None)
    @patch("polskiflow.checkpoint_store.save_checkpoint_completion", return_value=None)
    def test_failed_attempt_does_not_save_unconfirmed_retains_local_web_badge(self, save, rows):
        answers = self.answers()
        wrong = self.complete_native({**answers, next(iter(answers)): (next(iter(answers.values())) + 1) % 2})
        self.assertFalse(wrong["passed"])
        self.assertEqual(wrong["completion_status"], "not_passed")
        save.assert_not_called()
        native = self.complete_native(answers)
        self.assertTrue(native["passed"])
        self.assertEqual((native["completion_status"], native["completed_on"]), ("unconfirmed", None))
        web = self.client.post(self.path, answers)
        self.assertContains(web, 'data-checkpoint-sync="unconfirmed"')
        self.assertContains(web, "Повторить сохранение")
        self.assertContains(self.client.get("/learn/?level=A1"), "data-unit-mastered", count=1)
        self.assertEqual(self.client.get(self.list, **self.bearer).json()["data"]["completion_status"], "unconfirmed")

    @patch("polskiflow.checkpoint_store._rows")
    def test_spanish_today_does_not_fetch_checkpoint_badges(self, rows):
        self.assertEqual(self.client.get("/").status_code, 200)
        rows.assert_not_called()
