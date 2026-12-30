import json
import subprocess
from functools import partial
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from django.core.cache import cache
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from polskiflow import content
from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.lesson_draft_store import LessonDraftLoadResult
from polskiflow.progress_store import DashboardProgress, load_dashboard_progress
from polskiflow.pwa_version import PWA_SHELL_VERSION


class ContentCachingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_cache_disabled_detection(self):
        with patch.dict(content.connection.settings_dict, {"NAME": ":memory:"}):
            self.assertTrue(content._cache_disabled())
        with patch.dict(
            content.connection.settings_dict,
            {"NAME": "file:memorydb_default?mode=memory&cache=shared"},
        ):
            self.assertTrue(content._cache_disabled())
        with patch.dict(content.connection.settings_dict, {"NAME": "postgres"}):
            self.assertFalse(content._cache_disabled())

    def test_read_only_curriculum_queries_are_cached_and_isolated(self):
        with patch("polskiflow.content._cache_disabled", return_value=False):
            first_tasks = content.tasks()
            self.assertTrue(first_tasks)
            first_tasks[0]["title"] = "mutated"
            with self.assertNumQueries(0):
                second_tasks = content.tasks()
            self.assertNotEqual(second_tasks[0]["title"], "mutated")

            lesson_id = second_tasks[0]["id"]
            first_task = content.task(lesson_id)
            self.assertIsNotNone(first_task)
            first_task["title"] = "mutated"
            with self.assertNumQueries(0):
                self.assertNotEqual(content.task(lesson_id)["title"], "mutated")

            first_nav = content.lesson_navigation(lesson_id)
            self.assertIsNotNone(first_nav)
            first_nav["topic_title"] = "mutated"
            with self.assertNumQueries(0):
                self.assertNotEqual(content.lesson_navigation(lesson_id)["topic_title"], "mutated")

            first_topics = content.course_topics()
            self.assertTrue(first_topics)
            with self.assertNumQueries(0):
                self.assertEqual(len(content.course_topics()), len(first_topics))

            first_catalog = content.public_course_catalog()
            self.assertTrue(first_catalog)
            with self.assertNumQueries(0):
                self.assertEqual(len(content.public_course_catalog()), len(first_catalog))

            first_cards = content.flashcards("words")
            self.assertTrue(first_cards)
            first_cards[0]["polish"] = "mutated"
            with self.assertNumQueries(0):
                self.assertNotEqual(content.flashcards("words")[0]["polish"], "mutated")

            all_cards = content.flashcards()
            self.assertTrue(all_cards)
            with self.assertNumQueries(0):
                self.assertEqual(len(content.flashcards()), len(all_cards))

            first_grammar = content.grammar("grammar")
            self.assertIsNotNone(first_grammar)
            first_grammar["title"] = "mutated"
            with self.assertNumQueries(0):
                self.assertNotEqual(content.grammar("grammar")["title"], "mutated")

            first_quiz = content.quiz("quiz")
            self.assertTrue(first_quiz)
            first_quiz[0]["prompt"] = "mutated"
            with self.assertNumQueries(0):
                self.assertNotEqual(content.quiz("quiz")[0]["prompt"], "mutated")

            first_readings = content.reading_texts()
            self.assertTrue(first_readings)
            text_id = first_readings[0]["id"]
            first_readings[0]["title"] = "mutated"
            with self.assertNumQueries(0):
                self.assertNotEqual(content.reading_texts()[0]["title"], "mutated")

            first_text = content.reading_text(text_id)
            self.assertIsNotNone(first_text)
            first_text.paragraphs.append("mutated")
            with self.assertNumQueries(0):
                second_text = content.reading_text(text_id)
            self.assertNotIn("mutated", second_text.paragraphs)

    def test_missing_ids_are_not_cached(self):
        with patch("polskiflow.content._cache_disabled", return_value=False):
            self.assertIsNone(content.task("does-not-exist"))
            self.assertIsNone(content.lesson_navigation("does-not-exist"))
            self.assertIsNone(content.grammar("does-not-exist"))
            self.assertEqual(content.quiz("does-not-exist"), [])
            self.assertEqual(content.flashcards("does-not-exist"), [])
            self.assertIsNone(content.reading_text("does-not-exist"))
            self.assertIsNone(cache.get(content._cache_key("task:v1", "does-not-exist")))
            self.assertIsNone(cache.get(content._cache_key("reading-text:v1", "does-not-exist")))


@override_settings(SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon")
class ParallelReadWaterfallTests(TestCase):
    authorization = {"HTTP_AUTHORIZATION": "Bearer owner-token"}

    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "fixture-access"
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("fixture-owner", "qa@example.test"),
        )
        auth.start()
        self.addCleanup(auth.stop)

    def test_dashboard_progress_fetches_profile_and_completions_in_parallel(self):
        ready = Barrier(2)

        def fake_get_rows(table, _query, _token):
            ready.wait(timeout=2)
            if table == "profiles":
                return [{"display_name": "Ada", "level": "A2"}]
            return []

        with patch("polskiflow.progress_store._get_rows", side_effect=fake_get_rows):
            progress = load_dashboard_progress("access", "owner-1", "fallback")
        self.assertTrue(progress.available)
        self.assertEqual(progress.display_name, "Ada")
        self.assertEqual(progress.level, "A2")

    def test_home_flattens_daily_plan_draft_and_mistakes_into_one_wave(self):
        ready = Barrier(3)
        dashboard = DashboardProgress("QA", "A1", 0, frozenset(), True)

        def fake_plan(*_args):
            ready.wait(timeout=2)
            return (dashboard, [], 0, 0, 15, 0)

        def fake_read(value, *_args):
            ready.wait(timeout=2)
            return value

        with patch("polskiflow.auth_views._daily_plan", side_effect=fake_plan), \
             patch("polskiflow.auth_views.load_latest_lesson_draft", side_effect=partial(fake_read, None)), \
             patch("polskiflow.auth_views.load_mistakes", side_effect=partial(fake_read, [])):
            response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_bootstrap_and_today_api_reads_overlap(self):
        dashboard = DashboardProgress("QA", "A1", 0, frozenset(), True)
        for path in ("/api/v1/me/bootstrap/", "/api/v1/me/today/"):
            ready = Barrier(3)

            def fake_read(value, *_args):
                ready.wait(timeout=2)
                return value

            with self.subTest(path=path), \
                 patch("polskiflow.api_views.load_dashboard_progress", side_effect=partial(fake_read, dashboard)), \
                 patch("polskiflow.api_views.load_personal_words", side_effect=partial(fake_read, [])), \
                 patch("polskiflow.api_views.load_latest_lesson_draft_result", side_effect=partial(fake_read, LessonDraftLoadResult(True))):
                response = self.client.get(path, **self.authorization)
            self.assertEqual(response.status_code, 200)

    def test_achievements_api_reads_overlap(self):
        ready = Barrier(2)
        dashboard = DashboardProgress("QA", "A1", 0, frozenset(), True)

        def fake_read(value, *_args):
            ready.wait(timeout=2)
            return value

        with patch("polskiflow.api_views.load_dashboard_progress", side_effect=partial(fake_read, dashboard)), \
             patch("polskiflow.api_views.load_personal_words", side_effect=partial(fake_read, [])):
            response = self.client.get("/api/v1/me/achievements/", **self.authorization)
        self.assertEqual(response.status_code, 200)

    def test_reading_library_and_reader_reads_overlap(self):
        ready_lib = Barrier(2)
        dashboard = DashboardProgress("QA", "A1", 0, frozenset(), True)

        def fake_lib(value, *_args):
            ready_lib.wait(timeout=2)
            return value

        with patch("polskiflow.reading_views.load_dashboard_progress", side_effect=partial(fake_lib, dashboard)), \
             patch("polskiflow.reading_views.load_reading_bookmarks", side_effect=partial(fake_lib, set())):
            response = self.client.get("/reading/")
        self.assertEqual(response.status_code, 200)

        text_id = content.reading_texts()[0]["id"]
        ready_reader = Barrier(2)

        def fake_reader(value, *_args):
            ready_reader.wait(timeout=2)
            return value

        with patch("polskiflow.reading_views.load_reading_bookmarks", side_effect=partial(fake_reader, set())), \
             patch("polskiflow.reading_views.load_collection_summaries", side_effect=partial(fake_reader, [])):
            response = self.client.get(f"/reading/{text_id}/")
        self.assertEqual(response.status_code, 200)


class ShellAndPartialPerfTests(SimpleTestCase):
    def test_lesson_partial_script_unit_suite(self):
        result = subprocess.run(
            ["node", str(Path(__file__).with_name("test_lesson_partial.cjs"))],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_vercel_config_sets_immutable_static_cache_header(self):
        vercel_path = Path(__file__).resolve().parent.parent / "vercel.json"
        config = json.loads(vercel_path.read_text(encoding="utf-8"))
        rule = next(
            (item for item in config.get("headers", []) if item.get("source") == "/static/polskiflow/(.*)"),
            None,
        )
        self.assertIsNotNone(rule)
        cache_header = next(
            (h for h in rule.get("headers", []) if h.get("key") == "Cache-Control"),
            None,
        )
        self.assertEqual(cache_header, {"key": "Cache-Control", "value": "public, max-age=3600, stale-while-revalidate=86400"})

    def test_base_head_loads_stylesheet_before_scripts(self):
        request = RequestFactory().get("/")
        html = render_to_string(
            "base.html",
            {"request": request, "LANGUAGE_CODE": "ru", "pwa_shell_version": PWA_SHELL_VERSION},
        )
        head = html.split("</head>", 1)[0]
        css_pos = head.index(f"/static/polskiflow/app.css?shell={PWA_SHELL_VERSION}")
        first_script_pos = head.index("<script")
        self.assertLess(css_pos, first_script_pos)

    def test_service_worker_precaches_core_shell_scripts(self):
        source = self.client.get(reverse("service-worker")).content.decode()
        for asset in (
            "app.css",
            "favicon.svg",
            "i18n.js",
            "audio-session.js",
            "lesson-feedback.js",
            "visible-focus.js",
        ):
            self.assertIn(f'"/static/polskiflow/{asset}?shell={PWA_SHELL_VERSION}"', source)


class LessonPartialTemplateTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "fixture-access"
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("fixture-owner", "qa@example.test"),
        )
        auth.start()
        self.addCleanup(auth.stop)

    def test_lesson_page_loads_deferred_partial_script_without_hx_post(self):
        response = self.client.get("/lesson/grammar/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'<script src="/static/polskiflow/lesson-partial.js?shell={PWA_SHELL_VERSION}" defer></script>',
        )
        self.assertContains(response, 'document.addEventListener("htmx:afterSwap"')
        self.assertNotContains(response, "hx-post")
