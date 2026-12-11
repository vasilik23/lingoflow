"""Regression tests for P1 post-redesign CSS, a11y, and #540 UX fixes."""
import re
import subprocess
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.content import flashcards
from polskiflow.domain.lesson_state import sign_lesson_state
from polskiflow.learning.models import ReadingText
from polskiflow.progress_store import DashboardProgress
from polskiflow.test_theme_palette import contrast, palette

STATIC_DIR = Path(__file__).parent / "learning/static/polskiflow"
APP_CSS = STATIC_DIR / "app.css"


class PostRedesignCssAndA11yTests(SimpleTestCase):
    def setUp(self):
        self.css = APP_CSS.read_text()

    def test_legacy_dark_overrides_removed_and_hover_active_contrast_meets_aa(self):
        self.assertNotRegex(self.css, r':root\[data-theme="dark"\]\s+\.word-delete:hover')
        self.assertNotRegex(self.css, r':root\[data-theme="dark"\]\s+\.news-filters\s+a\b')
        self.assertNotRegex(self.css, r':root\[data-theme="dark"\]\s+\.back-button\b')
        self.assertNotRegex(self.css, r':root\[data-theme="dark"\]\s+\.icon-button\b')

        self.assertRegex(
            self.css,
            r"\.word-delete:hover\s*\{\s*background:\s*var\(--red\);\s*color:\s*var\(--on-danger\);",
        )
        for dark in (False, True):
            tokens = palette(dark)
            with self.subTest(dark=dark):
                self.assertGreaterEqual(contrast(tokens["--on-danger"], tokens["--red"]), 4.5)
                self.assertGreaterEqual(contrast(tokens["--primary-dark"], tokens["--primary-soft"]), 4.5)
                self.assertGreaterEqual(contrast(tokens["--text"], tokens["--surface-soft"]), 4.5)

    def test_practice_tile_icon_is_styled_globally_outside_practice_design(self):
        self.assertRegex(
            self.css,
            r"(?m)^\.practice-tile-icon,\s*\n\.practice-design \.practice-quick-links a > \.practice-tile-icon\s*\{[^}]*background:\s*var\(--primary-soft\);",
        )
        self.assertRegex(
            self.css,
            r"(?m)^\.practice-tile-icon \.ui-icon\s*\{\s*width:\s*1\.25rem;\s*height:\s*1\.25rem;\s*\}",
        )

    def test_grid_alignment_rules_handle_two_child_task_card_and_single_child_complete_next(self):
        self.assertRegex(
            self.css,
            r"\.task-card:not\(:has\(> \.task-icon\)\)\s*\{\s*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto;\s*\}",
        )
        self.assertRegex(
            self.css,
            r"\.complete-next:has\(> :only-child\)\s*\{\s*grid-template-columns:\s*minmax\(0,\s*1fr\);\s*\}",
        )

    def test_checkbox_and_radio_inputs_are_excluded_from_full_width_padded_input_rules(self):
        self.assertNotRegex(self.css, r"(?m)^input\s*\{\s*width:\s*100%;")
        self.assertRegex(
            self.css,
            r'(?m)^input:not\(\[type="checkbox"\]\):not\(\[type="radio"\]\)\s*\{\s*width:\s*100%;\s*padding:\s*\.9rem 1rem;',
        )
        self.assertRegex(
            self.css,
            r'\.catalog-filters :where\(input:not\(\[type="checkbox"\]\):not\(\[type="radio"\]\),\s*select\)',
        )
        self.assertRegex(
            self.css,
            r'(?m)^input\[type="checkbox"\],\s*input\[type="radio"\]\s*\{[^}]*width:\s*auto;[^}]*padding:\s*0;',
        )

    def test_listening_switcher_script_switches_sections_and_syncs_state(self):
        script_path = STATIC_DIR / "listening-player.js"
        harness = f"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function makeClassList(initial = []) {{
  const set = new Set(initial);
  return {{
    add: c => set.add(c),
    toggle: (c, force) => force ? set.add(c) : set.delete(c),
    contains: c => set.has(c),
  }};
}}

function makeSection(id) {{
  const radio = {{ disabled: false }};
  const audio = {{ paused: false, pause() {{ this.paused = true; }} }};
  return {{
    id,
    hidden: false,
    radio,
    audio,
    contains: () => false,
    querySelectorAll(sel) {{
      if (sel === 'input[type="radio"]') return [radio];
      if (sel === 'audio') return [audio];
      return [];
    }},
  }};
}}

function makeSwitchLink(targetId, initialSecondary) {{
  const listeners = {{}};
  const attrs = {{ href: '#' + targetId }};
  return {{
    dataset: {{ listeningSwitch: targetId }},
    hash: '#' + targetId,
    classList: makeClassList(initialSecondary ? ['compact-button', 'secondary'] : ['compact-button']),
    attrs,
    getAttribute(name) {{ return attrs[name] ?? null; }},
    setAttribute(name, value) {{ attrs[name] = String(value); }},
    removeAttribute(name) {{ delete attrs[name]; }},
    addEventListener(type, fn) {{ (listeners[type] ||= []).push(fn); }},
    click() {{ (listeners.click || []).forEach(fn => fn()); }},
  }};
}}

const sections = [
  makeSection('a1-a2-listening'),
  makeSection('b1-listening'),
  makeSection('b2-listening'),
  makeSection('listening-words'),
];
const switches = [
  makeSwitchLink('a1-a2-listening', false),
  makeSwitchLink('b1-listening', true),
  makeSwitchLink('b2-listening', true),
];
const selected = {{ value: 'a1-a2-listening', form: {{ classList: makeClassList() }} }};
const check = {{ disabled: false }};

const windowObj = {{
  location: {{ hash: '' }},
  addEventListener() {{}},
}};
const documentObj = {{
  querySelector(sel) {{
    if (sel === '[data-listening-active]') return selected;
    if (sel === '[data-listening-check]') return check;
    return null;
  }},
  querySelectorAll(sel) {{
    if (sel === '[data-listening-level]') return sections;
    if (sel === '[data-listening-switch]') return switches;
    if (sel === '.listening-format-link a, [data-listening-switch]') return switches;
    return [];
  }},
}};

vm.runInNewContext(fs.readFileSync({str(script_path)!r}, 'utf8'), {{
  window: windowObj,
  document: documentObj,
  setTimeout,
  clearTimeout,
}});

assert.equal(sections[0].hidden, false);
assert.equal(sections[1].hidden, true);
assert.equal(sections[0].radio.disabled, false);
assert.equal(sections[1].radio.disabled, true);
assert.equal(switches[0].getAttribute('aria-current'), 'location');
assert.equal(switches[0].classList.contains('secondary'), false);
assert.equal(switches[1].classList.contains('secondary'), true);

switches[1].click();
assert.equal(sections[0].hidden, true);
assert.equal(sections[1].hidden, false);
assert.equal(sections[0].radio.disabled, true);
assert.equal(sections[1].radio.disabled, false);
assert.equal(selected.value, 'b1-listening');
assert.equal(switches[0].getAttribute('aria-current'), null);
assert.equal(switches[0].classList.contains('secondary'), true);
assert.equal(switches[1].getAttribute('aria-current'), 'location');
assert.equal(switches[1].classList.contains('secondary'), false);

switches[2].click();
assert.equal(sections[2].hidden, false);
assert.equal(selected.value, 'b2-listening');
assert.equal(switches[2].getAttribute('aria-current'), 'location');
"""
        result = subprocess.run(
            ["node", "-e", harness],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@override_settings(AUTH_COOKIE_SECURE=False)
class PostRedesignUxFlowTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("user-p1", "learner@example.test"),
        )
        auth.start()
        self.addCleanup(auth.stop)

    def test_polish_lesson_completion_keeps_single_h1_for_partial_and_full_page(self):
        page = self.client.get("/lesson/words/")
        self.assertEqual(len(re.findall(r"<h1\b", page.content.decode())), 1)

        last_index = len(flashcards("words")) - 1
        state = sign_lesson_state("user-p1", "words", "words", last_index, last_index)
        partial = self.client.post(
            "/lesson/words/step/",
            {"action": "know", "state": state},
            headers={"HX-Request": "true"},
        )
        partial_html = partial.content.decode()
        self.assertEqual(len(re.findall(r"<h1\b", partial_html)), 0)
        self.assertIn('<h2 class="lesson-complete-title">Урок завершён</h2>', partial_html)

        full = self.client.post(
            "/lesson/words/step/",
            {"action": "know", "state": state},
        )
        full_html = full.content.decode()
        self.assertEqual(len(re.findall(r"<h1\b", full_html)), 1)
        self.assertIn('<h1 class="lesson-complete-title">Урок завершён</h1>', full_html)

    @patch("polskiflow.auth_views.save_profile_settings", return_value=True)
    @patch("polskiflow.auth_views.load_dashboard_progress")
    def test_profile_safe_next_return_flow_and_open_redirect_protection(
        self, mocked_progress, mocked_save
    ):
        mocked_progress.return_value = DashboardProgress("Learner", "A1", 0, frozenset(), True)

        for route in ("/course/", "/reading/", "/writing/", "/listening/", "/interaction/"):
            with self.subTest(route=route):
                response = self.client.get(route)
                encoded = route.replace("/", "%2F")
                self.assertContains(response, f'href="/settings/?next={encoded}#profile-course-level"')

        for lang, back_label in (("ru", "Вернуться"), ("pl", "Wróć"), ("en", "Go back")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                get_resp = self.client.get("/settings/?next=/writing/")
                self.assertContains(get_resp, '<input type="hidden" name="next" value="/writing/">', html=True)
                self.assertContains(get_resp, 'href="/writing/"')
                self.assertContains(get_resp, back_label)

        self.assertRedirects(self.client.get("/profile/?next=/writing/"),
                             "/settings/?next=%2Fwriting%2F#profile-course-level", fetch_redirect_response=False)
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        post_ok = self.client.post(
            "/settings/",
            {"form_action": "profile", "display_name": "Anna", "level": "B1", "daily_goal_minutes": "15", "next": "/writing/"},
        )
        self.assertRedirects(post_ok, "/writing/", fetch_redirect_response=False)
        mocked_save.assert_called()

        for unsafe_next in (
            "https://evil.example/phish",
            "http://evil.example/",
            "//evil.example/path",
            r"/\evil.example/",
            "javascript:alert(1)",
        ):
            with self.subTest(unsafe_next=unsafe_next):
                bad_get = self.client.get("/settings/", {"next": unsafe_next})
                self.assertEqual(bad_get.context["return_next"], "")
                self.assertNotContains(bad_get, unsafe_next)
                bad_post = self.client.post(
                    "/settings/",
                    {"form_action": "profile", "display_name": "Anna", "level": "B1", "daily_goal_minutes": "15", "next": unsafe_next},
                )
                self.assertEqual(bad_post.status_code, 200)
                self.assertContains(bad_post, "Профиль сохранён")

    def test_listening_in_page_level_switcher_defaults_to_profile_and_localizes(self):
        with patch("polskiflow.auth_views.load_profile_level", return_value="B1"):
            for lang, nav_label in (
                ("ru", "Уровень аудирования"),
                ("pl", "Poziom słuchania"),
                ("en", "Listening level"),
            ):
                with self.subTest(lang=lang):
                    self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                    response = self.client.get("/listening/")
                    self.assertEqual(response.context["listening_active_section"], "b1-listening")
                    self.assertContains(response, f'aria-label="{nav_label}"')
                    self.assertContains(response, 'data-listening-switch="a1-a2-listening"')
                    self.assertContains(response, 'data-listening-switch="b1-listening" aria-current="location"')
                    self.assertContains(response, 'data-listening-switch="b2-listening"')
                    self.assertNotContains(response, "level-fallback-notice")

    def test_other_exercises_are_collapsed_by_default_in_both_trainers(self):
        for lang, label in (("ru", "Другие упражнения"), ("pl", "Inne ćwiczenia"), ("en", "Other exercises")):
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
            for path in ("/listening/", "/interaction/", "/interaction/?level=A2"):
                with self.subTest(lang=lang, path=path):
                    response = self.client.get(path)
                    if path == "/listening/":
                        self.assertContains(response, '<details class="exercise-support level-exercise-options listening-other-levels">', count=1)
                        self.assertContains(response, f"<span>{label}</span>", html=True)
                        self.assertContains(response, 'class="listening-heading-text"', count=5)
                        self.assertNotContains(response, 'class="practice-screen-links"')
                        self.assertNotContains(response, '<p class="eyebrow">Аудирование</p>')
                    else:
                        self.assertContains(response, '<details class="exercise-support level-exercise-options">', count=1)
                        self.assertContains(response, f"<strong>{label}</strong>", html=True)

    def test_writing_keeps_draft_delete_next_to_editor_and_exam_out_of_workspace(self):
        response = self.client.get("/writing/")
        body = response.content.decode()
        self.assertContains(response, "data-reset-draft hidden")
        self.assertLess(body.index("data-writing-draft"), body.index("data-reset-draft"))
        self.assertLess(body.index("data-reset-draft"), body.index("data-check-draft"))
        self.assertNotContains(response, 'class="writing-exam-link"')

    def test_interaction_respects_profile_level_updates_headings_and_back_to_course_link(self):
        with patch("polskiflow.interaction_views.load_profile_level", return_value="A1"):
            a1 = self.client.get("/interaction/")
            self.assertEqual(a1.context["active_interaction_level"], "A1")
            self.assertContains(a1, "Практика A1")
            self.assertContains(a1, "Устная практика A1")
            self.assertNotContains(a1, "Устная часть B1")
            self.assertContains(a1, 'href="/course/?level=A1"')
            self.assertNotContains(a1, 'href="/course/?level=B1"')
            self.assertContains(a1, "Познакомиться в новой группе")
            self.assertNotContains(a1, "Выбрать подходящий регистр")

            b1 = self.client.get("/interaction/?level=B1")
            self.assertEqual(b1.context["active_interaction_level"], "B1")
            self.assertContains(b1, "Устная часть B1")
            self.assertContains(b1, 'href="/course/?level=B1"')
            self.assertContains(b1, "Договориться о плане")

            for lang, expected_label in (
                ("pl", "Praktyka ustna A1"),
                ("en", "Speaking practice A1"),
            ):
                with self.subTest(lang=lang):
                    self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                    localized = self.client.get("/interaction/")
                    self.assertContains(localized, expected_label)

    def test_c1_c2_profiles_open_native_trainers_without_b2_fallback_notice(self):
        for profile_level in ("C1", "C2"):
            with patch("polskiflow.auth_views.load_profile_level", return_value=profile_level), patch(
                "polskiflow.interaction_views.load_profile_level", return_value=profile_level
            ):
                for route in ("/writing/", "/listening/", "/interaction/"):
                    with self.subTest(level=profile_level, route=route):
                        response = self.client.get(route)
                        self.assertEqual(response.status_code, 200)
                        self.assertNotContains(response, 'class="level-fallback-notice"')

    def test_reading_library_empty_state_points_to_profile_settings_in_all_languages(self):
        ReadingText.objects.filter(level="C2").update(is_active=False)
        expected = {
            "ru": "Измени уровень курса в настройках профиля или загляни позже.",
            "pl": "Zmień poziom kursu w ustawieniach profilu lub zajrzyj później.",
            "en": "Change your course level in profile settings or check back later.",
        }
        for lang, message in expected.items():
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get("/reading/?level=C2")
                self.assertContains(response, message)
                self.assertNotContains(response, "Выбери другой уровень или загляни позже.")
                self.assertContains(response, 'href="/settings/?next=%2Freading%2F#profile-course-level"')
