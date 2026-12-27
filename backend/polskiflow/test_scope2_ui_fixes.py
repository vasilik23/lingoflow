"""Regression tests for Scope 2 web UI/UX fixes."""
import re
import subprocess
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.learning.models import Course, Lesson, Question, ReadingText, Topic
from polskiflow.test_theme_palette import contrast, palette

STATIC_DIR = Path(__file__).parent / "learning/static/polskiflow"
APP_CSS = STATIC_DIR / "app.css"


class Scope2CssFixesTests(SimpleTestCase):
    def setUp(self):
        self.css = APP_CSS.read_text()

    def test_warning_tokens_meet_wcag_aa_contrast_in_light_and_dark_themes(self):
        for dark in (False, True):
            tokens = palette(dark)
            with self.subTest(dark=dark):
                self.assertIn("--warning", tokens)
                self.assertIn("--warning-soft", tokens)
                self.assertGreaterEqual(
                    contrast(tokens["--warning"], tokens["--warning-soft"]),
                    4.5,
                )

    def test_missing_form_and_mistake_utility_rules_exist(self):
        self.assertRegex(self.css, r"\.form-success\s*\{[^}]*--green-soft")
        self.assertRegex(self.css, r"\.form-message\.warning\s*\{[^}]*--warning-soft")
        self.assertRegex(self.css, r"\.filter-search-row\s*\{[^}]*display:\s*flex")
        self.assertRegex(self.css, r"\.mistake-queue-meta\s*\{[^}]*justify-content:\s*space-between")

    def test_home_plan_grid_uses_full_width_task_cards_on_desktop(self):
        desktop_match = re.search(
            r"@media\s*\(min-width:\s*900px\)\s*\{[^}]*\.home-plan-grid\s*\{\s*grid-template-columns:\s*minmax\(0,\s*1fr\);",
            self.css,
        )
        self.assertIsNotNone(desktop_match)
        self.assertRegex(
            self.css,
            r"\.home-plan-grid\s+\.task-list\s*\{\s*grid-template-columns:\s*repeat\(auto-fit,\s*minmax\(18rem,\s*1fr\)\);",
        )
        self.assertRegex(
            self.css,
            r"\.practice-section-nav\[data-course-practice-nav\]\s*\{[^}]*width:\s*100%;\s*max-width:\s*none;",
        )

    def test_reader_word_selected_state_keeps_high_contrast_without_action_hover_override(self):
        self.assertRegex(
            self.css,
            r"\.reader-word:hover,\s*\.reader-word\.selected,\s*\.reader-word\[aria-pressed=\"true\"\]\s*\{[^}]*background:\s*var\(--primary-soft\);\s*color:\s*var\(--text\);",
        )
        self.assertIn("button:not(.reader-word)", self.css)
        for dark in (False, True):
            tokens = palette(dark)
            with self.subTest(dark=dark):
                self.assertGreaterEqual(contrast(tokens["--text"], tokens["--primary-soft"]), 4.5)

    def test_grids_avoid_orphan_trailing_columns(self):
        self.assertRegex(
            self.css,
            r"@media\s*\(min-width:\s*760px\)\s*\{\s*\.learning-space-grid\s*\{\s*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\);",
        )
        self.assertNotRegex(
            self.css,
            r"\.practice-hub-grid\s*\{\s*grid-template-columns:\s*repeat\(3,",
        )
        self.assertRegex(
            self.css,
            r"\.public-demo-steps\s*\{[^}]*grid-template-columns:\s*repeat\(3,\s*minmax\(0,\s*1fr\)\);",
        )
        self.assertNotRegex(
            self.css,
            r"\.public-demo-steps\s*\{\s*grid-template-columns:\s*repeat\(2,",
        )
        self.assertRegex(
            self.css,
            r"\.profile-stats\.weekly-stats\s*\{\s*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\);",
        )


class Scope2ScriptBehaviorTests(SimpleTestCase):
    def test_b1_run_review_focuses_section_heading_and_details_summary(self):
        script_path = STATIC_DIR / "b1-run-review.js"
        harness = f"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function makeElement(tagName, attrs = {{}}) {{
  const listeners = {{}};
  return {{
    tagName,
    attrs: {{...attrs}},
    dataset: {{}},
    hidden: false,
    open: false,
    scrolled: false,
    focused: false,
    children: [],
    hasAttribute(name) {{ return Object.prototype.hasOwnProperty.call(this.attrs, name); }},
    setAttribute(name, value) {{ this.attrs[name] = String(value); }},
    append() {{}},
    addEventListener(type, fn) {{ (listeners[type] ||= []).push(fn); }},
    dispatch(type, event) {{ (listeners[type] || []).forEach(fn => fn(event)); }},
    scrollIntoView() {{ this.scrolled = true; }},
    focus() {{ this.focused = true; }},
    querySelector(sel) {{
      if (sel === 'summary') return this.children.find(c => c.tagName === 'SUMMARY') || null;
      if (sel === 'h2, h3') return this.children.find(c => c.tagName === 'H2' || c.tagName === 'H3') || null;
      return null;
    }},
    querySelectorAll() {{ return []; }},
  }};
}}

const heading = makeElement('H2');
const sectionTarget = makeElement('SECTION');
sectionTarget.children.push(heading);

const summary = makeElement('SUMMARY');
const detailsTarget = makeElement('DETAILS');
detailsTarget.children.push(summary);

const sectionLink = makeElement('A');
sectionLink.hash = '#src-section';
const detailsLink = makeElement('A');
detailsLink.hash = '#src-details';

const controls = makeElement('DIV');
const empty = makeElement('P');
const review = makeElement('SECTION');
review.contains = el => el === sectionTarget || el === detailsTarget;
review.querySelector = sel => sel === '[data-review-filters]' ? controls : sel === '[data-review-empty]' ? empty : null;
review.querySelectorAll = sel => sel === '[data-review-source-link]' ? [sectionLink, detailsLink] : [];

const targets = {{ 'src-section': sectionTarget, 'src-details': detailsTarget }};
const document = {{
  querySelectorAll: sel => sel === '[data-run-review]' ? [review] : [],
  getElementById: id => targets[id] || null,
  createTextNode: text => text,
}};

vm.runInNewContext(fs.readFileSync({str(script_path)!r}, 'utf8'), {{ document }});

let prevented = false;
sectionLink.dispatch('click', {{ preventDefault() {{ prevented = true; }} }});
assert.equal(prevented, true);
assert.equal(sectionTarget.scrolled, true);
assert.equal(heading.attrs.tabindex, '-1');
assert.equal(heading.focused, true);

prevented = false;
detailsLink.dispatch('click', {{ preventDefault() {{ prevented = true; }} }});
assert.equal(prevented, true);
assert.equal(detailsTarget.open, true);
assert.equal(detailsTarget.scrolled, true);
assert.equal(summary.focused, true);
assert.equal(summary.hasAttribute('tabindex'), false);
"""
        result = subprocess.run(
            ["node", "-e", harness],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_mission_language_switch_exits_cleanly_without_public_languages_form(self):
        script_path = STATIC_DIR / "mission-language-switch.js"
        harness = f"""
const fs = require('node:fs');
const vm = require('node:vm');
const document = {{ querySelector: () => null, getElementById: () => null }};
const window = {{ location: {{ href: 'https://lingoflow.example/demo/?level=B1&mission=meeting' }} }};
vm.runInNewContext(fs.readFileSync({str(script_path)!r}, 'utf8'), {{ document, window, URL }});
"""
        result = subprocess.run(
            ["node", "-e", harness],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@override_settings(AUTH_COOKIE_SECURE=False)
class Scope2TemplateAndViewFixesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        course = Course.objects.create(id="scope2-course", title="A1", level="A1", position=30)
        topic = Topic.objects.create(id="scope2-topic", course=course, title="Scope2 topic", position=0)
        lesson = Lesson.objects.create(
            id="scope2-lesson",
            topic=topic,
            kind="quiz",
            title="Test",
            plan_title="Урок Scope2",
        )
        Question.objects.create(
            lesson=lesson,
            prompt="Pytanie Scope2",
            options=["źle", "dobrze"],
            correct=1,
            explanation="Wyjaśnienie",
            position=0,
        )
        ReadingText.objects.create(
            id="scope2-reading",
            topic=topic,
            title="Tekst Scope2",
            description="Opis tekstu",
            level="A1",
            paragraphs=["Ala ma kota."],
            glossary={"kota": {"lemma": "kot", "translation": "кот", "part_of_speech": "существительное"}},
        )

    def sign_in(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("22222222-2222-4222-8222-222222222222", "learner@example.test"),
        )
        auth.start()
        self.addCleanup(auth.stop)

    @patch("polskiflow.mistake_views.load_mistakes", return_value=[{"lesson_id": "scope2-lesson", "question_position": 0}])
    def test_mistake_practice_uses_readable_queue_meta_instead_of_progress_bar(self, _load):
        self.sign_in()
        response = self.client.get("/mistakes/practice/")
        self.assertContains(response, 'class="mistake-queue-meta"')
        self.assertNotContains(response, 'class="lesson-progress"')
        self.assertContains(response, "Урок Scope2")

    def test_reader_organizing_tools_use_a_native_disclosure(self):
        self.sign_in()
        response = self.client.get("/reading/scope2-reading/")
        self.assertRegex(
            response.content.decode(),
            r'<details class="card content-tools reader-tools" id="reading-collection">\s*<summary>',
        )
        self.assertContains(response, 'class="reader-disclosure-toggle"')
        self.assertNotContains(response, "content-tools-toggle")

    def test_auth_recovery_removes_duplicate_brand_and_localizes_eyebrows(self):
        cases = (
            ("/forgot-password/", {"ru": "Забыли пароль?", "pl": "Nie pamiętasz hasła?", "en": "Forgot your password?"}),
            ("/reset-password/", {"ru": "Создайте новый пароль", "pl": "Utwórz nowe hasło", "en": "Create a new password"}),
            ("/resend-confirmation/", {"ru": "Отправить письмо ещё раз", "pl": "Wyślij email ponownie", "en": "Send the letter again"}),
        )
        for path, expected in cases:
            for lang, heading in expected.items():
                with self.subTest(path=path, lang=lang):
                    self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                    response = self.client.get(path)
                    self.assertNotContains(response, 'class="auth-brand"')
                    self.assertNotContains(response, 'class="eyebrow"')
                    self.assertContains(response, f"<h1>{heading}</h1>", html=True)
                    self.assertNotContains(response, "Odzyskiwanie dostępu")

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_public_heading_hidden_for_signed_in_users_and_shown_for_guests(self):
        paths = ("/demo/", "/demo/?level=B1&mission=meeting", "/demo/es/")
        for path in paths:
            with self.subTest(mode="guest", path=path):
                guest = self.client.get(path)
                self.assertContains(guest, '<header class="public-heading')
                expected_register = "/register/?course=es" if path == "/demo/es/" else "/register/"
                self.assertContains(guest, f'class="compact-button secondary entry-login-link" href="{expected_register}"')
        self.sign_in()
        for path in paths:
            with self.subTest(mode="signed_in", path=path):
                signed_in = self.client.get(path)
                self.assertNotContains(signed_in, '<header class="public-heading')
                self.assertContains(signed_in, 'class="app-toolbar"')

    def test_polish_training_screens_share_a_back_link_and_one_title(self):
        self.sign_in()
        for path, title in (
            ("/listening/", "Аудирование"),
            ("/writing/", "Письменные ответы"),
            ("/interaction/", "Говорение"),
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, 'class="practice-screen-header"', count=1)
                self.assertContains(response, '<a class="back-button" href="/practice/"')
                self.assertContains(response, f"<h1>{title}</h1>", count=1)

    def test_speaking_timer_on_interaction_page_uses_aria_live_off(self):
        self.sign_in()
        response = self.client.get(reverse("interaction-practice"))
        self.assertContains(response, 'class="speaking-timer" role="timer" aria-live="off"')
        self.assertNotContains(response, 'class="speaking-timer" role="timer" aria-live="polite"')

    @patch("polskiflow.saved_views.load_reading_bookmarks", return_value={"scope2-reading"})
    @patch("polskiflow.saved_views.load_lesson_bookmarks", return_value=set())
    def test_saved_page_exposes_remove_bookmark_button_for_readings(self, _lessons, _readings):
        self.sign_in()
        response = self.client.get("/saved/")
        self.assertContains(response, 'action="/reading/scope2-reading/bookmark/"')
        self.assertContains(response, '<input type="hidden" name="saved" value="0">')
        self.assertContains(response, '<input type="hidden" name="next" value="/saved/">')

    @patch("polskiflow.reading_views.set_reading_bookmark", return_value=True)
    def test_toggle_reading_bookmark_honors_safe_next_and_rejects_external_url(self, save):
        self.sign_in()
        safe = self.client.post("/reading/scope2-reading/bookmark/", {"saved": "0", "next": "/saved/"})
        self.assertRedirects(safe, "/saved/", fetch_redirect_response=False)
        save.assert_called_with("access", "22222222-2222-4222-8222-222222222222", "scope2-reading", False)

        unsafe = self.client.post(
            "/reading/scope2-reading/bookmark/",
            {"saved": "0", "next": "https://evil.example/"},
        )
        self.assertRedirects(unsafe, "/reading/scope2-reading/", fetch_redirect_response=False)
