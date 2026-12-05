from datetime import date, datetime
import io
import json
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from polskiflow import study_review_store as store

OWNER = "bbdb49e6-dfbf-4504-873e-883bf1f6b317"
TODAY = date(2026, 12, 3)


def raw(lesson_id="cafe", **overrides):
    return {
        "user_id": OWNER, "study_language": "es", "lesson_id": lesson_id,
        "completed_on": None, "due_on": None, "last_reviewed_on": None,
        **overrides,
    }


def response(rows):
    return io.BytesIO(json.dumps(rows).encode())


@override_settings(SUPABASE_URL="https://study.invalid/", SUPABASE_ANON_KEY="publishable")
@patch("polskiflow.study_review_store.urlopen")
class StudyReviewStoreTests(SimpleTestCase):
    def test_scoped_read_and_typed_dates(self, urlopen):
        urlopen.return_value = response([raw(completed_on="2026-12-01", due_on="2026-12-03")])
        result = store.load_study_rows("account-token", OWNER, "es")
        self.assertEqual(result, {"cafe": store.StudyRow("cafe", date(2026, 12, 1), TODAY)})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.headers["Authorization"], "Bearer account-token")
        self.assertEqual(request.headers["Apikey"], "publishable")
        parsed = urlsplit(request.full_url)
        self.assertEqual(parsed.path, "/rest/v1/study_lesson_state")
        self.assertEqual(parse_qs(parsed.query)["study_language"], ["eq.es"])
        self.assertEqual(parse_qs(parsed.query)["user_id"], [f"eq.{OWNER}"])

    def test_pagination_fetches_after_last_id(self, urlopen):
        urlopen.side_effect = [response([raw("cafe"), raw("directions")]), response([raw("intro")])]
        with patch.object(store, "_PAGE_SIZE", 2):
            rows = store.load_study_rows("account-token", OWNER, "es")
        self.assertEqual(set(rows), {"cafe", "directions", "intro"})
        second = urlopen.call_args_list[1].args[0]
        self.assertEqual(parse_qs(urlsplit(second.full_url).query)["lesson_id"], ["gt.directions"])

    def test_empty_is_distinct_from_missing_schema_or_corrupt_data(self, urlopen):
        urlopen.side_effect = [
            response([]), URLError("unavailable"), response({"message": "missing"}),
            response([raw(user_id="foreign")]), response([raw(study_language="it")]),
            response([raw(due_on="not-a-date")]), response([raw(last_reviewed_on="2026-12-03")]),
        ]
        self.assertEqual(store.load_study_rows("owner-token", OWNER, "es"), {})
        for _ in range(6):
            self.assertIsNone(store.load_study_rows("owner-token", OWNER, "es"))

    def test_write_never_transmits_owner_or_phrase_text(self, urlopen):
        due = date(2026, 12, 4)
        urlopen.side_effect = [
            response([raw("intro", completed_on="2026-12-03")]),
            response([raw("intro", completed_on="2026-12-03", due_on="2026-12-04")]),
            response([raw("intro", completed_on="2026-12-03", due_on="2026-12-04", last_reviewed_on="2026-12-03")]),
            response([raw(due_on="2026-12-04")]),
        ]
        for write, action in (
            (store.finish_study_lesson, "finish"), (store.save_study_phrase, "save"),
            (store.complete_study_review, "review"),
        ):
            self.assertIsNotNone(write("owner-token", OWNER, "es", "intro", TODAY))
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "POST")
            self.assertEqual(urlsplit(request.full_url).path, "/rest/v1/rpc/apply_study_lesson_action")
            self.assertEqual(json.loads(request.data), {
                "p_study_language": "es", "p_lesson_id": "intro",
                "p_action": action, "p_today": TODAY.isoformat(),
            })
        result = store.import_study_review_due("owner-token", OWNER, "es", "cafe", due, TODAY)
        self.assertEqual(result, store.StudyRow("cafe", due_on=due))
        self.assertEqual(json.loads(urlopen.call_args.args[0].data), {
            "p_study_language": "es", "p_lesson_id": "cafe", "p_action": "import",
            "p_today": "2026-12-03", "p_legacy_due_on": "2026-12-04",
        })

    def test_rating_rpc_sends_only_supported_action_and_study_keys(self, urlopen):
        for rating, due in (("hard", date(2026, 12, 4)), ("recalled", date(2026, 12, 6))):
            urlopen.return_value = response([raw(due_on=due.isoformat(), last_reviewed_on=TODAY.isoformat())])
            result = store.complete_study_review("owner-token", OWNER, "es", "cafe", TODAY, rating=rating)
            self.assertEqual(result.due_on, due)
            self.assertEqual(json.loads(urlopen.call_args.args[0].data), {
                "p_study_language": "es", "p_lesson_id": "cafe",
                "p_action": "review_" + rating, "p_today": TODAY.isoformat(),
            })
        urlopen.reset_mock()
        self.assertIsNone(store.complete_study_review("owner-token", OWNER, "it", "cafe", TODAY, rating="hard"))
        self.assertIsNone(store.complete_study_review("owner-token", OWNER, "es", "cafe", TODAY, rating="other"))
        urlopen.assert_not_called()

    def test_invalid_or_unconfigured_actions_do_not_call_network(self, urlopen):
        self.assertIsNone(store.load_study_rows(None, OWNER, "es"))
        self.assertIsNone(store.load_study_rows("token", OWNER, "pl-pl"))
        self.assertIsNone(store.load_study_rows("token", OWNER, "es&query"))
        self.assertIsNone(store.finish_study_lesson("token", OWNER, "es", "../cafe", TODAY))
        self.assertIsNone(store.finish_study_lesson("token", OWNER, "es", "cafe", datetime(2026, 12, 3)))
        self.assertIsNone(store.import_study_review_due("token", OWNER, "es", "intro", TODAY, TODAY))
        self.assertIsNone(store.import_study_review_due("token", OWNER, "es", "cafe", date(2026, 12, 9), TODAY))
        urlopen.assert_not_called()

    def test_write_rejects_mismatched_response(self, urlopen):
        urlopen.return_value = response([raw("directions")])
        self.assertIsNone(store.save_study_phrase("owner-token", OWNER, "es", "cafe", TODAY))

    def test_account_export_excludes_private_row_id_and_content(self, urlopen):
        self.assertIsNone(store.study_rows_for_export(None, "es"))
        self.assertEqual(store.study_rows_for_export({}, "es"), [])
        self.assertEqual(
            store.study_rows_for_export({"cafe": store.StudyRow("cafe", TODAY)}, "es"),
            [{
                "study_language": "es", "lesson_id": "cafe",
                "completed_on": TODAY.isoformat(), "due_on": None, "last_reviewed_on": None,
            }],
        )
        urlopen.assert_not_called()
