import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from django.test import SimpleTestCase, override_settings

from polskiflow.privacy_export_store import DATASETS, OPTIONAL_DATASETS, PAGE_SIZE, load_privacy_export


def _response(rows):
    return BytesIO(json.dumps(rows).encode())


def _error(status, code=None, message=None):
    return HTTPError(
        "https://project.supabase.co", status, "upstream", {},
        _response({"code": code, "message": message}),
    )


def _route(request):
    url = urlsplit(request.full_url)
    return url.path.rsplit("/", 1)[-1], parse_qs(url.query)


@override_settings(
    SUPABASE_URL="https://project.supabase.co",
    SUPABASE_ANON_KEY="anon",
    SUPABASE_AUTH_TIMEOUT=2,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
    CHECKPOINT_ACCOUNT_SYNC_ENABLED=False,
)
class PrivacyExportStoreTests(SimpleTestCase):
    @patch("polskiflow.privacy_export_store.urlopen")
    def test_loads_every_dataset_with_owner_filter_and_no_user_id_field(self, urlopen):
        def fetch(request, **_):
            table, query = _route(request)
            return _response([{"value": table}] if query["offset"] == ["0"] else [])

        urlopen.side_effect = fetch

        result = load_privacy_export("access", "user-123")

        self.assertTrue(result.available)
        self.assertEqual(set(result.datasets), set(DATASETS) | set(OPTIONAL_DATASETS))
        self.assertEqual(result.datasets["lesson_drafts"], [{"value": "lesson_drafts"}])
        for call in urlopen.call_args_list:
            request = call.args[0]
            self.assertIn("eq.user-123", request.full_url)
            self.assertNotIn("user_id%2C", request.full_url)
            self.assertEqual(request.headers["Authorization"], "Bearer access")

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_legacy_web_reviews_use_normal_owner_scoping_without_changing_default(self, fetch):
        review = {"card_id": "old-card", "repetitions": 2, "next_review_date": "2026-10-12"}

        def read(request, **_):
            table, query = _route(request)
            if table != "flashcard_reviews":
                return _response([])
            self.assertEqual(query["user_id"], ["eq.user-123"])
            self.assertEqual(query["order"], ["card_id.asc"])
            self.assertNotIn("user_id", query["select"][0].split(","))
            self.assertEqual(request.headers["Authorization"], "Bearer access")
            self.assertEqual(request.get_method(), "GET")
            return _response([review] if query["offset"] == ["0"] else [])

        fetch.side_effect = read
        export = load_privacy_export("access", "user-123", include_legacy_reviews=True)
        self.assertTrue(export.available)
        self.assertEqual(export.datasets["flashcard_reviews"], [review])

        fetch.reset_mock()
        default_export = load_privacy_export("access", "user-123")
        self.assertNotIn("flashcard_reviews", default_export.datasets)
        self.assertFalse(any(_route(call.args[0])[0] == "flashcard_reviews" for call in fetch.call_args_list))

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_legacy_web_reviews_only_skip_confirmed_absence(self, fetch):
        for status, code, available in ((404, "PGRST205", True), (403, "42501", False)):
            with self.subTest(status=status):
                def read(request, **_):
                    if _route(request)[0] == "flashcard_reviews":
                        raise _error(status, code)
                    return _response([])

                fetch.side_effect = read
                export = load_privacy_export("access", "user-123", include_legacy_reviews=True)
                self.assertEqual(export.available, available)
                self.assertNotIn("flashcard_reviews", export.datasets)

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_paginates_without_silent_truncation(self, urlopen):
        first_page = [{"lesson_id": str(index)} for index in range(PAGE_SIZE)]
        def fetch(request, **_):
            table, query = _route(request)
            return _response({
                0: first_page[:3], 3: first_page[3:], PAGE_SIZE: [{"lesson_id": "last"}],
            }.get(int(query["offset"][0]), []) if table == "lesson_completions" else [])

        urlopen.side_effect = fetch

        result = load_privacy_export("access", "user-123")

        self.assertTrue(result.available)
        self.assertEqual(len(result.datasets["lesson_completions"]), PAGE_SIZE + 1)
        completion_urls = [
            call.args[0].full_url for call in urlopen.call_args_list
            if "/lesson_completions?" in call.args[0].full_url
        ]
        self.assertIn("offset=3", completion_urls[1])
        self.assertIn(f"offset={PAGE_SIZE}", completion_urls[2])

    @patch("polskiflow.privacy_export_store.urlopen", side_effect=TimeoutError)
    def test_any_upstream_failure_rejects_partial_export(self, _urlopen):
        result = load_privacy_export("access", "user-123")
        self.assertFalse(result.available)
        self.assertEqual(result.datasets, {})

    def test_missing_configuration_is_unavailable(self):
        with override_settings(SUPABASE_URL=""):
            self.assertFalse(load_privacy_export("access", "user-123").available)

    @patch('polskiflow.privacy_export_store.urlopen')
    def test_retention_metadata_is_in_existing_owner_scoped_datasets(self, urlopen):
        urlopen.side_effect = lambda *args, **kwargs: _response([])
        self.assertTrue(load_privacy_export('access', 'user-123').available)
        queries = {urlsplit(call.args[0].full_url).path.split('/')[-1]: parse_qs(urlsplit(call.args[0].full_url).query) for call in urlopen.call_args_list}
        self.assertIn('last_request_at', queries['profiles']['select'][0])
        self.assertIn('activity_tracking_started_at', queries['profiles']['select'][0])
        self.assertIn('closed_at', queries['user_feedback']['select'][0])
        self.assertEqual(queries['profiles']['id'], ['eq.user-123'])
        self.assertEqual(queries['user_feedback']['user_id'], ['eq.user-123'])

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_existing_optional_tables_are_exported_even_when_sync_disabled(self, fetch):
        def read(request, **_):
            table, query = _route(request)
            return _response([{"key": table}] if table in OPTIONAL_DATASETS and query["offset"] == ["0"] else [])

        fetch.side_effect = read
        export = load_privacy_export("access", "user-123")
        self.assertTrue(export.available)
        for table in OPTIONAL_DATASETS:
            self.assertEqual(export.datasets[table], [{"key": table}])
        for call in fetch.call_args_list:
            request = call.args[0]
            table, query = _route(request)
            self.assertEqual(query["id" if table == "profiles" else "user_id"], ["eq.user-123"])
            self.assertEqual(request.headers["Authorization"], "Bearer access")
            self.assertEqual(request.get_method(), "GET")

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_absence_requires_optional_off_and_known_missing_table_error(self, fetch):
        def read(request, **_):
            table, _query = _route(request)
            if table in {"study_lesson_state", "user_course_preferences", "user_subscriptions"}:
                raise _error(404, "PGRST205")
            if table == "checkpoint_completions":
                raise _error(404, "42P01", 'relation "public.checkpoint_completions" does not exist')
            return _response([])

        fetch.side_effect = read
        export = load_privacy_export("access", "user-123")
        self.assertTrue(export.available)
        self.assertEqual(set(export.datasets), set(DATASETS))
        with override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True):
            self.assertFalse(load_privacy_export("access", "user-123").available)
        with override_settings(CHECKPOINT_ACCOUNT_SYNC_ENABLED=True):
            self.assertFalse(load_privacy_export("access", "user-123").available)

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_optional_upstream_failures_are_not_treated_as_absence(self, fetch):
        for error in (
            lambda: _error(401, "PGRST301"),
            lambda: _error(403, "42501"),
            lambda: _error(404, "PGRST125"),
            lambda: _error(404, "42P01", 'relation "public.dependent_table" does not exist'),
            lambda: _error(500),
            lambda: URLError("unavailable"),
        ):
            def read(request, **_):
                table, _query = _route(request)
                if table == "checkpoint_completions":
                    raise error()
                return _response([])

            fetch.side_effect = read
            export = load_privacy_export("access", "user-123")
            self.assertFalse(export.available)
            self.assertEqual(export.datasets, {})

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_optional_disappearance_after_rows_and_invalid_rows_fail_closed(self, fetch):
        def read(request, **_):
            table, query = _route(request)
            if table == "study_lesson_state":
                if query["offset"] != ["0"]:
                    raise _error(404, "PGRST205")
                return _response([{"value": "row"}])
            return _response([])

        fetch.side_effect = read
        self.assertFalse(load_privacy_export("access", "user-123").available)
        fetch.side_effect = lambda *args, **kwargs: _response([{}, None])
        self.assertFalse(load_privacy_export("access", "user-123").available)

    @patch("polskiflow.privacy_export_store.urlopen")
    def test_transient_gateway_failure_retries_same_read_and_is_bounded(self, fetch):
        attempts = 0

        def read(request, **_):
            nonlocal attempts
            table, _query = _route(request)
            if table == "profiles":
                attempts += 1
                if attempts == 1:
                    raise _error(503)
            return _response([])

        fetch.side_effect = read
        self.assertTrue(load_privacy_export("access", "user-123").available)
        first, retry = [
            call.args[0] for call in fetch.call_args_list if _route(call.args[0])[0] == "profiles"
        ]
        self.assertIs(first, retry)
        fetch.reset_mock(side_effect=True)

        def unavailable(request, **_):
            if _route(request)[0] == "profiles":
                raise _error(503)
            return _response([])

        fetch.side_effect = unavailable
        self.assertFalse(load_privacy_export("access", "user-123").available)
        self.assertEqual(sum(
            _route(call.args[0])[0] == "profiles" for call in fetch.call_args_list
        ), 2)
