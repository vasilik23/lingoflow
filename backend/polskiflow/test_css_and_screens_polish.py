"""Regression tests for P2 app.css refactor and remaining redesigned screens."""
import re
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.learning.models import Course, Lesson, ReadingText, Topic
from polskiflow.progress_store import CompletionHistoryPage, DashboardProgress
from polskiflow.test_theme_palette import contrast, palette

APP_CSS = Path(__file__).parent / "learning/static/polskiflow/app.css"


class AppCssRefactorTests(SimpleTestCase):
    def setUp(self):
        self.css = APP_CSS.read_text()

    def test_app_nav_is_consolidated_without_duplicate_redefinition_sprawl(self):
        base_nav_blocks = re.findall(r"(?m)^\.app-nav\s*\{", self.css)
        self.assertEqual(len(base_nav_blocks), 1)
        indented_nav_blocks = re.findall(r"(?m)^  \.app-nav\s*\{", self.css)
        # Exactly one mobile floating dock block and one desktop floating sidebar block.
        self.assertEqual(len(indented_nav_blocks), 2)
        self.assertIn("prefers-reduced-transparency: reduce", self.css)
        self.assertIn("prefers-contrast: more", self.css)
        self.assertIn("forced-colors: active", self.css)

    def test_app_toolbar_is_sticky_with_real_backdrop_blur_and_fallbacks(self):
        self.assertRegex(
            self.css,
            r"\.app-toolbar\s*\{[^}]*position:\s*sticky;[^}]*top:\s*0;[^}]*z-index:\s*30;",
        )
        self.assertRegex(
            self.css,
            r"@supports[^{]+\{[\s\S]*?\.app-toolbar::before\s*\{[^}]*background:\s*var\(--chrome-toolbar-glass\);[^}]*backdrop-filter:\s*blur\(",
        )
        self.assertRegex(
            self.css,
            r"@media \(prefers-reduced-transparency: reduce\), \(prefers-contrast: more\), \(forced-colors: active\)\s*\{[^}]*\.app-toolbar::before[^}]*backdrop-filter:\s*none;",
        )

    def test_segmented_control_tokens_unify_filter_and_tab_strips(self):
        for token in (
            "--segment-track-bg",
            "--segment-track-border",
            "--segment-track-radius",
            "--segment-item-radius",
            "--segment-item-height",
            "--segment-active-bg",
            "--segment-active-color",
            "--segment-active-border",
        ):
            self.assertIn(token, self.css)
        for selector in (
            ".practice-section-nav",
            ".account-navigation",
            ".listening-level-switcher",
            ".practice-level-selector",
            ".news-filters",
            ".personal-learning-nav",
            ".history-periods",
            ".learning-section-nav",
            ".learn-level-picker",
        ):
            self.assertIn(selector, self.css)

    def test_provably_dead_legacy_selectors_are_pruned_and_dark_contrast_holds(self):
        for dead in (
            ".learn-level-picker--six",
            ".practice-hero",
            ".exam-hero",
            ".writing-callout",
            ".diagnostic-callout",
            ".news-entry::before",
            ".nav-link-search",
        ):
            self.assertNotIn(dead, self.css)
        for dark in (False, True):
            tokens = palette(dark)
            with self.subTest(dark=dark):
                self.assertGreaterEqual(contrast(tokens["--primary-dark"], tokens["--primary-soft"]), 4.5)
                self.assertGreaterEqual(contrast(tokens["--muted"], tokens["--surface-soft"]), 4.5)
                self.assertGreaterEqual(contrast(tokens["--text"], tokens["--surface"]), 4.5)


@override_settings(AUTH_COOKIE_SECURE=False)
class RemainingScreensPolishTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        course = Course.objects.create(id="p2-a1", title="A1", level="A1", position=95)
        topic = Topic.objects.create(id="p2-topic", course=course, title="Путешествия", position=0)
        Lesson.objects.create(
            id="p2-lesson",
            topic=topic,
            kind="words",
            title="Podróż",
            plan_title="Путешествия и билеты",
            subtitle="A1",
            description="Билеты на поезд",
            minutes=6,
        )
        ReadingText.objects.create(
            id="p2-reading",
            topic=topic,
            title="Podróż pociągiem",
            description="Короткий текст о путешествии",
            level="A1",
            paragraphs=["Pociąg odjeżdża o ósmej."],
            glossary={},
        )

    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("11111111-1111-4111-8111-111111111111", "learner@example.test"),
        )
        auth.start()
        self.addCleanup(auth.stop)

    @patch("polskiflow.collection_views.load_reading_bookmarks", return_value={"p2-reading"})
    @patch("polskiflow.collection_views.load_lesson_bookmarks", return_value={"p2-lesson"})
    @patch(
        "polskiflow.collection_views.load_collections",
        return_value=(
            [{"id": "11111111-1111-4111-8111-111111111112", "name": "Поездка"}],
            [
                {
                    "id": "11111111-1111-4111-8111-111111111113",
                    "collection_id": "11111111-1111-4111-8111-111111111112",
                    "content_type": "lesson",
                    "content_id": "p2-lesson",
                }
            ],
        ),
    )
    def test_collections_uses_redesigned_header_and_svg_icons(self, *_):
        response = self.client.get("/collections/")
        html = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
        self.assertIn('class="practice-screen-header"', html)
        self.assertIn('class="materials-screen"', html)
        self.assertIn('class="ui-icon"', html)
        self.assertNotIn(">×<", html)

    @patch(
        "polskiflow.note_views.load_lesson_notes",
        return_value=[{"lesson_id": "p2-lesson", "body": "Заметка о поезде", "updated_at": "2026-10-01T10:00:00Z"}],
    )
    def test_notes_replaces_undefined_classes_and_uses_redesigned_header(self, _):
        response = self.client.get("/notes/")
        html = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
        self.assertIn('class="practice-screen-header"', html)
        self.assertIn('class="card materials-search notes-filter"', html)
        self.assertIn('class="reading-result-summary"', html)
        self.assertNotIn('class="result-count"', html)
        self.assertNotIn("catalog-filter ", html)

    @patch(
        "polskiflow.history_views.load_dashboard_progress",
        return_value=DashboardProgress("Learner", "A1", 3, frozenset({"p2-lesson"}), True, frozenset({"p2-lesson"})),
    )
    @patch(
        "polskiflow.history_views.load_completion_history",
        return_value=CompletionHistoryPage(rows=(), page=1, has_previous=False, has_next=False, available=True),
    )
    @patch("polskiflow.history_views.load_personal_words", return_value=[])
    def test_history_and_progress_overview_replace_raw_stat_glyphs_with_svg(self, *_):
        response = self.client.get("/history/")
        html = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
        stat_cards = re.findall(r'<article class="card profile-stat[\s\S]*?</article>', html)
        self.assertEqual(len(stat_cards), 8)
        for card in stat_cards:
            self.assertIn('class="ui-icon"', card)
            for raw_glyph in ("🔥", "◷", "◇", "▦", "●", ">✓<"):
                self.assertNotIn(raw_glyph, card)

    @patch("polskiflow.search_views.load_lesson_bookmarks", return_value={"p2-lesson"})
    def test_search_uses_redesigned_header_and_svg_icons(self, _):
        response = self.client.get("/search/?q=Путешествия")
        html = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
        self.assertIn('class="practice-screen-header"', html)
        self.assertIn('class="ui-icon"', html)
        self.assertNotIn("⌕", html)
        self.assertNotIn("☆", html)

    @patch(
        "polskiflow.reading_views.latest_official_news",
        return_value=[{"title": "Wiadomość", "url": "https://example.test/n1", "source": "RSS", "category_label": "Kraj", "published": "2026-10-01"}],
    )
    def test_reading_library_and_news_use_redesigned_headers_and_svg_icons(self, _):
        library = self.client.get("/reading/")
        lib_html = library.content.decode()
        self.assertEqual(library.status_code, 200)
        self.assertEqual(len(re.findall(r"<h1\b", lib_html)), 1)
        self.assertIn('class="practice-screen-header"', lib_html)
        self.assertNotIn("◷", lib_html)

        news = self.client.get("/news/")
        news_html = news.content.decode()
        self.assertEqual(news.status_code, 200)
        self.assertEqual(len(re.findall(r"<h1\b", news_html)), 1)
        self.assertIn('class="practice-screen-header"', news_html)
        self.assertIn('class="news-card-external"', news_html)
        self.assertNotIn("↗", news_html)
        self.assertNotIn("📰", news_html)

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    def test_diagnostic_feedback_practice_and_b1_timed_screens_render_cleanly(self, _):
        routes = (
            "/diagnostic/",
            "/feedback/",
            "/exam/b1/mock/",
            "/exam/b1/simulation/",
            "/exam/b1/simulation/?part=reading",
            "/exam/b1/run/",
            "/writing/exam/b1/",
        )
        for route in routes:
            with self.subTest(route=route):
                response = self.client.get(route)
                html = response.content.decode()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
                self.assertIn('class="practice-screen-header"', html)
                self.assertIn('class="ui-icon"', html)

        practice = self.client.get("/practice/")
        practice_html = practice.content.decode()
        self.assertEqual(practice.status_code, 200)
        self.assertNotIn("practice-card--violet", practice_html)
        self.assertNotIn("practice-card--amber", practice_html)
