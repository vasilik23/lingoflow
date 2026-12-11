import json
from datetime import datetime, timezone
from urllib.error import URLError
from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.lesson_state import sign_lesson_state
from polskiflow.learning.models import Flashcard, Lesson, LessonFlashcard
from polskiflow.learning_funnel import observe, observe_lesson_completion
from polskiflow.progress_store import CompletionSaveResult
from polskiflow.study_review_store import StudyRow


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

    @patch("polskiflow.learning_funnel.urlopen")
    def test_completion_hook_rejects_disabled_unacknowledged_and_unknown_dimensions(self, transport):
        self.assertFalse(observe_lesson_completion("es", "cafe", acknowledged=False))
        self.assertFalse(observe_lesson_completion("it", "cafe", acknowledged=True))
        self.assertFalse(observe_lesson_completion("es", "learner@example.test", acknowledged=True))
        with self.settings(LEARNING_FUNNEL_ENABLED=False):
            self.assertFalse(observe_lesson_completion("es", "cafe", acknowledged=True))
        transport.assert_not_called()


@override_settings(
    LEARNING_FUNNEL_ENABLED=True, LEARNING_FUNNEL_SERVICE_KEY="test-key",
    SUPABASE_URL="https://db.example.test", SUPABASE_ANON_KEY="test-anon",
    STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
)
class CourseCompletionFunnelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        lesson = Lesson.objects.create(id="metric-words", kind="words", title="Fixture")
        card = Flashcard.objects.create(id="metric-word", polish="słowo", translation="word")
        LessonFlashcard.objects.create(lesson=lesson, flashcard=card, position=0)

    def setUp(self):
        auth = patch("polskiflow.auth.authenticate_access_token")
        self.authenticate = auth.start()
        self.addCleanup(auth.stop)
        self.client.cookies[ACCESS_COOKIE] = "learner-token"
        self.bearer = {"HTTP_AUTHORIZATION": "Bearer learner-token"}
        self.authenticate.return_value = SupabaseUser("learner-identifier", "learner@example.test")

    def assert_count(self, transport, course, lesson):
        transport.assert_called_once()
        request = transport.call_args.args[0]
        self.assertEqual(json.loads(request.data), {
            "p_event": "lesson_complete", "p_language": course, "p_lesson": lesson,
        })
        self.assertNotIn("learner-token", str(request.header_items()))

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True)
    @patch("polskiflow.learning_funnel.urlopen")
    @patch("polskiflow.package_course_views.load_study_rows", return_value={})
    def test_italian_today_and_catalogue_open_use_existing_browser_funnel(self, load, transport):
        self.authenticate.return_value = SupabaseUser("00000000-0000-4000-8000-000000000001", "learner@example.test")
        endpoint = "/metrics/learning/"

        def metric(event, activity=""):
            return self.client.post(endpoint, {"event": event, "language": "it-pilot", "lesson": activity},
                                    content_type="application/json")

        self.assertEqual(metric("today_open").status_code, 400)
        self.assertEqual(self.client.post("/profile/study-language/", {"study_language": "it-pilot"}).status_code, 302)
        self.assertContains(self.client.get("/"), 'data-learning-event="today_open" data-learning-language="it-pilot"')
        lesson = self.client.get("/learn/italian-pilot/reading-hotel/")
        self.assertContains(lesson, 'data-learning-language="it-pilot" data-learning-lesson="reading-hotel"')
        self.assertNotContains(self.client.get("/practice/"), 'data-learning-language="it-pilot"')
        self.assertEqual(metric("today_open").status_code, 204)
        self.assertEqual(metric("lesson_open", "reading-hotel").status_code, 204)
        self.assertEqual(metric("lesson_open", "invented-id").status_code, 400)
        self.assertEqual(metric("lesson_complete", "reading-hotel").status_code, 400)
        self.assertEqual(metric("audio_play", "reading-hotel").status_code, 400)
        self.assertEqual([json.loads(call.args[0].data) for call in transport.call_args_list], [
            {"p_event": "today_open", "p_language": "it-pilot", "p_lesson": ""},
            {"p_event": "lesson_open", "p_language": "it-pilot", "p_lesson": "reading-hotel"},
        ])

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True)
    @patch("polskiflow.learning_funnel.urlopen", side_effect=URLError("metrics unavailable"))
    @patch("polskiflow.package_course_views.finish_study_lesson")
    @patch("polskiflow.package_course_views._mutation_rate_limit", return_value=None)
    @patch("polskiflow.package_course_views.load_study_rows", return_value={})
    def test_italian_completion_is_observed_only_after_save_even_when_funnel_is_down(
        self, load, rate, finish, transport,
    ):
        self.authenticate.return_value = SupabaseUser("00000000-0000-4000-8000-000000000001", "learner@example.test")
        key = "reading-hotel"
        url = f"/learn/italian-pilot/{key}/"
        self.assertEqual(self.client.post(url, {"answer": "dieci"}).status_code, 200)
        finish.assert_not_called()
        finish.return_value = None
        self.assertEqual(self.client.post(url, {"answer": "7"}).status_code, 503)
        transport.assert_not_called()
        finish.return_value = StudyRow(key, completed_on=datetime.now(timezone.utc).date())
        self.assertContains(self.client.post(url, {"answer": "sette"}), "Урок завершён")
        self.assert_count(transport, "it-pilot", key)

    @patch("polskiflow.learning_funnel.urlopen")
    @patch("polskiflow.api_views.record_lesson_result_event")
    def test_polish_api_counts_a_new_receipt_and_not_retries_or_rejected_results(self, store, transport):
        today = datetime.now(timezone.utc)
        payload = {
            "event_id": str(uuid4()), "lesson_id": "metric-words",
            "plan_date": today.date().isoformat(), "completed_at": today.isoformat(),
            "cards_total": 1, "cards_known": 1, "contract_version": "1.0",
            "client_instance_id": "never-observed-client",
        }
        def post(url, **authorization):
            return self.client.post(url, payload, content_type="application/json", **authorization)

        api = "/api/v1/me/lesson-results/"
        store.side_effect = [{"status": "created"}, {"status": "duplicate"}, {"status": "conflict"}, None]
        self.assertEqual(post(api, **self.bearer).status_code, 201)
        self.assertEqual(post(api, **self.bearer).status_code, 200)
        self.assertEqual(post(api, **self.bearer).status_code, 409)
        self.assertEqual(post(api, **self.bearer).status_code, 503)
        self.assert_count(transport, "pl", "metric-words")
        store.side_effect = None
        store.return_value = {"status": "created"}
        transport.reset_mock(side_effect=True)
        self.assertEqual(post(api + "session/").status_code, 201)
        self.assert_count(transport, "pl", "metric-words")

    @patch("polskiflow.learning_funnel.urlopen", side_effect=URLError("metrics unavailable"))
    @patch("polskiflow.spanish_api_views.save_study_phrase")
    @patch("polskiflow.spanish_api_views.finish_study_lesson")
    def test_spanish_api_counts_only_a_confirmed_finish_even_if_metrics_fail(self, finish, save, transport):
        today = datetime.now(timezone.utc).date()
        save.return_value = StudyRow("cafe", due_on=today)
        finish.side_effect = [None, StudyRow("cafe"), StudyRow("cafe", completed_on=today)]
        self.authenticate.return_value = SupabaseUser("learner-identifier", "learner@example.test", study_language="es")
        route = "/api/v1/study/es/lessons/cafe/action/"
        def post(action):
            return self.client.post(route, {"action": action}, content_type="application/json", **self.bearer)

        self.assertEqual(post("save").status_code, 200)
        self.assertEqual(post("finish").status_code, 503)
        self.assertEqual(post("finish").status_code, 503)
        transport.assert_not_called()
        response = post("finish")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["data"]["state"]["completed"])
        self.assert_count(transport, "es", "cafe")

    @patch("polskiflow.learning_funnel.urlopen")
    @patch("polskiflow.lesson_views.delete_lesson_draft")
    @patch("polskiflow.lesson_views.save_lesson_completion_result")
    def test_polish_web_emits_only_when_storage_acknowledges_finish(self, save, delete_draft, transport):
        save.side_effect = [
            CompletionSaveResult(saved=False, retryable=True),
            CompletionSaveResult(saved=True, retryable=False),
        ]
        for _ in range(2):
            token = sign_lesson_state("learner-identifier", "metric-words", "words", 0, 0)
            response = self.client.post("/lesson/metric-words/step/", {"action": "know", "state": token},
                                        HTTP_HX_REQUEST="true")
            self.assertEqual(response.status_code, 200)
        self.assert_count(transport, "pl", "metric-words")

    @patch("polskiflow.learning_funnel.urlopen")
    @patch("polskiflow.study_review_store.load_study_rows", return_value={})
    @patch("polskiflow.study_review_store.finish_study_lesson")
    def test_spanish_web_preserves_receipt_only_metric(self, finish, load, transport):
        today = datetime.now(timezone.utc).date()
        finish.side_effect = [None, StudyRow("cafe", completed_on=today)]
        self.authenticate.return_value = SupabaseUser("learner-identifier", "learner@example.test", study_language="es")
        route = "/pilot/es/a1/cafe/?phase=write"
        self.assertEqual(self.client.post(route, {"action": "finish"}).status_code, 503)
        transport.assert_not_called()
        self.assertEqual(self.client.post(route, {"action": "finish"}).status_code, 302)
        self.assert_count(transport, "es", "cafe")
