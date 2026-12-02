from datetime import datetime, timezone
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from django.test import SimpleTestCase, override_settings

from polskiflow.b1_mock_store import load_b1_mock_attempts, save_b1_mock_attempt


@override_settings(SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon")
class B1MockStoreTests(SimpleTestCase):
    def test_production_migration_enforces_owner_scope_and_minimal_grants(self):
        migration = Path(__file__).parents[2] / "supabase/migrations/20261001075719_b1_mock_attempts.sql"
        sql = migration.read_text()
        self.assertIn("enable row level security", sql)
        self.assertIn("revoke all on table public.b1_mock_attempts from anon, authenticated", sql)
        self.assertIn("grant select, insert", sql)
        self.assertIn("using ((select auth.uid()) = user_id)", sql)
        self.assertIn("with check ((select auth.uid()) = user_id)", sql)
        self.assertIn("references auth.users(id) on delete cascade", sql)
        self.assertNotIn("grant update", sql)
        self.assertNotIn("grant delete", sql)

    @patch("polskiflow.b1_mock_store.urlopen")
    def test_saves_only_owner_and_aggregate_module_scores(self, mocked_urlopen):
        response = MagicMock(status=201)
        response.__enter__.return_value = response
        mocked_urlopen.return_value = response
        result = {"attempt_version": "b1-weekly-v2", "modules": (
            {"id": "listening", "correct": 2},
            {"id": "reading", "correct": 1},
            {"id": "grammar", "correct": 2},
        )}

        self.assertTrue(save_b1_mock_attempt(
            "access", "user-123", "11111111-1111-4111-8111-111111111111", result
        ))

        request = mocked_urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.headers["Authorization"], "Bearer access")
        self.assertEqual(payload, {
            "user_id": "user-123",
            "attempt_id": "11111111-1111-4111-8111-111111111111",
            "attempt_version": "b1-weekly-v2",
            "listening_correct": 2, "reading_correct": 1, "grammar_correct": 2,
        })
        self.assertNotIn("answers", payload)
        self.assertIn("on_conflict=user_id%2Cattempt_id", request.full_url)
        self.assertEqual(
            request.headers["Prefer"],
            "resolution=ignore-duplicates,return=minimal",
        )

    def test_idempotency_migration_is_compatible_and_keeps_rls_grants(self):
        migration = Path(__file__).parents[2] / "supabase/migrations/20261002090000_b1_mock_attempt_id.sql"
        sql = migration.read_text()
        self.assertIn("attempt_id uuid not null default gen_random_uuid()", sql)
        self.assertIn("unique index if not exists b1_mock_attempts_user_attempt_key", sql)
        self.assertIn("(user_id, attempt_id)", sql)
        self.assertNotIn("grant ", sql)
        self.assertNotIn("policy", sql)

    @patch("polskiflow.b1_mock_store.urlopen")
    def test_load_is_owner_scoped_bounded_and_newest_first(self, mocked_urlopen):
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b'[{"listening_correct":2,"reading_correct":1,"grammar_correct":2,"attempt_version":"b1-weekly-v2"}]'
        mocked_urlopen.return_value = response

        rows = load_b1_mock_attempts("access", "user-123", 999)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["variant_label"], "Вариант 2")
        url = mocked_urlopen.call_args.args[0].full_url
        self.assertIn("user_id=eq.user-123", url)
        self.assertIn("limit=12", url)
        self.assertIn("order=attempted_at.desc", url)

        window = (datetime(2026, 11, 23, tzinfo=timezone.utc), datetime(2026, 11, 30, tzinfo=timezone.utc))
        load_b1_mock_attempts("access", "user-123", 1, window=window)
        filters = parse_qs(urlsplit(mocked_urlopen.call_args.args[0].full_url).query)
        self.assertEqual(filters["attempted_at"], ["gte.2026-11-23T00:00:00+00:00", "lt.2026-11-30T00:00:00+00:00"])
        self.assertEqual(filters["user_id"], ["eq.user-123"])
        self.assertEqual(filters["limit"], ["1"])

    @patch("polskiflow.b1_mock_store.urlopen", side_effect=TimeoutError)
    def test_data_api_failure_is_distinct_from_empty_history(self, _mocked_urlopen):
        self.assertIsNone(load_b1_mock_attempts("access", "user-123"))
