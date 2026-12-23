from unittest.mock import patch

from django.test import SimpleTestCase

from polskiflow.monitoring import init_sentry, scrub_event


class SentryMonitoringTests(SimpleTestCase):
    def test_empty_dsn_skips_initialization(self):
        with patch("sentry_sdk.init") as mock_init:
            self.assertFalse(init_sentry(""))
            mock_init.assert_not_called()

    def test_valid_dsn_initializes_with_pii_disabled_and_scrubber(self):
        with patch("sentry_sdk.init") as mock_init:
            result = init_sentry(
                "https://public@o1.ingest.sentry.io/42",
                environment="production",
                release="abc123",
                traces_sample_rate=0.1,
            )
        self.assertTrue(result)
        mock_init.assert_called_once()
        kwargs = mock_init.call_args.kwargs
        self.assertFalse(kwargs["send_default_pii"])
        self.assertEqual(kwargs["environment"], "production")
        self.assertEqual(kwargs["release"], "abc123")
        self.assertEqual(kwargs["traces_sample_rate"], 0.1)
        self.assertIs(kwargs["before_send"], scrub_event)

    def test_scrub_event_removes_headers_cookies_and_user_pii(self):
        event = {
            "request": {
                "cookies": {"sb_access": "secret"},
                "data": {"password": "123"},
                "headers": {
                    "Authorization": "Bearer secret",
                    "Cookie": "sb_access=secret",
                    "Accept": "text/html",
                },
            },
            "user": {"id": "u1", "email": "user@example.com", "ip_address": "1.2.3.4"},
        }
        cleaned = scrub_event(event)
        self.assertNotIn("cookies", cleaned["request"])
        self.assertNotIn("data", cleaned["request"])
        self.assertEqual(cleaned["request"]["headers"]["Authorization"], "[Filtered]")
        self.assertEqual(cleaned["request"]["headers"]["Cookie"], "[Filtered]")
        self.assertEqual(cleaned["request"]["headers"]["Accept"], "text/html")
        self.assertEqual(cleaned["user"], {"id": "u1"})
