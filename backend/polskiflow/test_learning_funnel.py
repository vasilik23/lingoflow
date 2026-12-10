import json
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, override_settings

from polskiflow.learning_funnel import observe


@override_settings(LEARNING_FUNNEL_ENABLED=True, LEARNING_FUNNEL_SERVICE_KEY="test-key", SUPABASE_URL="https://db.example.test")
class LearningFunnelTest(SimpleTestCase):
    def request(self, **payload):
        request = RequestFactory().post("/metrics/learning/", json.dumps(payload), content_type="application/json")
        request.supabase_user = SimpleNamespace(id="00000000-0000-4000-8000-000000000001")
        return request

    @patch("polskiflow.learning_funnel.urlopen")
    def test_only_bounded_dimensions_are_sent(self, transport):
        request = self.request(event="audio_play", language="es", lesson="cafe")
        self.assertEqual(observe(request).status_code, 204)
        wire = json.loads(transport.call_args.args[0].data)
        self.assertEqual(wire, {"p_event": "audio_play", "p_language": "es", "p_lesson": "cafe"})

    @patch("polskiflow.learning_funnel.urlopen")
    def test_rejects_untrusted_dimensions_and_client_completions(self, transport):
        payloads = [
            {"event": "lesson_complete", "language": "es", "lesson": "cafe"},
            {"event": "lesson_open", "language": "es", "lesson": "non-catalogue"},
            {"event": "audio_play", "language": "es", "lesson": "cafe", "learner_text": "discard"},
        ]
        for payload in payloads:
            self.assertEqual(observe(self.request(**payload)).status_code, 400)
        transport.assert_not_called()
