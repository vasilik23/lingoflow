from datetime import date, timedelta
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow import spanish_listening_gap, study_review_store as store
from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_interactive import (
    INTERACTIVE_COOKIE,
    KINDS,
    interactive_storage_key,
)
from polskiflow.spanish_lessons import BY_ID, LESSONS
from polskiflow.spanish_pilot import VOCAB_COOKIE, vocab_storage_key
from polskiflow.study_review_store import StudyRow

OWNER = "eb3a9699-6dee-4820-9071-1417c2d5a659"
SECOND = "25eff205-50af-46cf-a20d-8701c9a0b6d2"
DB_LESSON_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
DAY = date(2026, 12, 7)


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishInteractiveProgressTests(TestCase):
    def setUp(self):
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            side_effect=lambda token: SupabaseUser(
                SECOND if token == "second" else OWNER,
                "learner@example.test",
                "pl" if token == "pl" else "es",
            ),
        )
        auth.start()
        self.addCleanup(auth.stop)
        self.client.cookies[ACCESS_COOKIE] = "es"

    def _all_interactive_pairs(self):
        pairs = []
        for lesson in LESSONS:
            for key, _, build in KINDS:
                if build(lesson):
                    pairs.append((lesson.id, key))
        return pairs

    def test_storage_keys_match_supabase_study_lesson_state_check_constraint(self):
        pairs = self._all_interactive_pairs()
        self.assertEqual(len(pairs), 35)
        lesson_ids = set(BY_ID)
        for lesson_id, kind in pairs:
            key = interactive_storage_key(lesson_id, kind)
            self.assertRegex(key, DB_LESSON_ID_RE)
            self.assertNotIn(key, lesson_ids)
        for lesson in LESSONS:
            lengths = {len(lesson.vocab[locale]) for locale in ("ru", "pl", "en")}
            self.assertEqual(len(lengths), 1, msg=f"Locale vocab length mismatch for {lesson.id}")
            for idx in range(len(lesson.vocab["ru"])):
                vkey = vocab_storage_key(lesson.id, idx)
                self.assertRegex(vkey, DB_LESSON_ID_RE)
                self.assertNotIn(vkey, lesson_ids)

    def test_complete_endpoint_persists_signed_cookie_enforces_csrf_and_rejects_invalid(self):
        url = reverse("spanish-interactive-complete", args=["cafe", "phrase_builder"])
        self.assertEqual(self.client.get(url).status_code, 405)

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.cookies[ACCESS_COOKIE] = "es"
        self.assertEqual(csrf_client.post(url).status_code, 403)
        page = csrf_client.get(reverse("spanish-interactive-practice", args=["cafe"]))
        token = csrf_client.cookies["csrftoken"].value
        self.assertContains(page, f'data-complete-url="{url}"')

        ok = csrf_client.post(url, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json(), {
            "ok": True, "lesson_id": "cafe", "kind": "phrase_builder", "completed": True, "synced": False,
        })
        cookie_key = next(k for k in csrf_client.cookies if k.startswith(INTERACTIVE_COOKIE))
        practice = csrf_client.get(reverse("practice-hub"))
        self.assertEqual(practice.context["interactive"]["completed_count"], 1)
        self.assertEqual(practice.context["interactive"]["total_count"], 35)

        # Second account does not see first account's interactive completion.
        other = Client()
        other.cookies[ACCESS_COOKIE] = "second"
        other.cookies[cookie_key] = csrf_client.cookies[cookie_key].value
        self.assertEqual(other.get(reverse("practice-hub")).context["interactive"]["completed_count"], 0)

        # Tampered cookie is ignored cleanly.
        csrf_client.cookies[cookie_key] = csrf_client.cookies[cookie_key].value + "tampered"
        self.assertEqual(csrf_client.get(reverse("practice-hub")).context["interactive"]["completed_count"], 0)

        # Guest completion persists via guest signed cookie without requiring auth.
        guest = Client()
        guest_res = guest.post(url)
        self.assertEqual(guest_res.status_code, 200)
        self.assertTrue(guest_res.json()["ok"])
        self.assertTrue(any(k.startswith(f"{INTERACTIVE_COOKIE}_guest") for k in guest.cookies))

        # Invalid lesson, invalid kind, or mismatched kind for lesson return 404.
        self.assertEqual(self.client.post(reverse("spanish-interactive-complete", args=["missing", "phrase_builder"])).status_code, 404)
        self.assertEqual(self.client.post(reverse("spanish-interactive-complete", args=["cafe", "unknown_kind"])).status_code, 404)
        self.assertEqual(self.client.post(reverse("spanish-interactive-complete", args=["cafe", "roleplay"])).status_code, 404)

    @override_settings(
        STUDY_ACCOUNT_SYNC_ENABLED=True,
        SUPABASE_URL="https://project.invalid",
        SUPABASE_ANON_KEY="test-key",
    )
    def test_interactive_completion_syncs_to_supabase_without_inflating_lesson_count(self):
        storage_key = interactive_storage_key("a2-yesterday", "listening_gap")
        rows = {}

        def fake_finish(_token, _owner, _lang, lesson_id, today):
            rows[lesson_id] = StudyRow(lesson_id, completed_on=today)
            return rows[lesson_id]

        with (
            patch("polskiflow.spanish_interactive.timezone.localdate", return_value=DAY),
            patch("polskiflow.study_review_store.finish_study_lesson", side_effect=fake_finish) as finish_mock,
            patch("polskiflow.study_review_store.load_study_rows", side_effect=lambda *_: dict(rows)),
        ):
            res = self.client.post(reverse("spanish-interactive-complete", args=["a2-yesterday", "listening-gap"]))
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json()["synced"])
            finish_mock.assert_called_once_with("es", OWNER, "es", storage_key, DAY)

            # New browser without cookie sees synced interactive completion, while lesson count stays 0 / 13.
            fresh = Client()
            fresh.cookies[ACCESS_COOKIE] = "es"
            practice = fresh.get(reverse("practice-hub"))
            self.assertEqual(practice.context["study_state"]["completed_count"], 0)
            self.assertEqual(practice.context["study_state"]["total_lessons"], 35)
            self.assertEqual(practice.context["interactive"]["completed_count"], 1)
            self.assertContains(practice, "Выполнено 1 / 35")

    def test_catalog_completion_badges_and_counts_in_all_locales(self):
        for lesson_id, kind in (
            ("cafe", "phrase_builder"),
            ("introductions", "listening_gap"),
            ("shopping", "roleplay"),
        ):
            self.assertEqual(
                self.client.post(reverse("spanish-interactive-complete", args=[lesson_id, kind])).status_code, 200,
            )

        for locale, progress_text, badge_text in (
            ("ru", "Выполнено 3 / 35", "✓ Выполнено"),
            ("pl", "Ukończono 3 / 35", "✓ Ukończono"),
            ("en", "Completed 3 / 35", "✓ Completed"),
        ):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                practice = self.client.get(reverse("practice-hub"))
                self.assertContains(practice, progress_text)
                self.assertContains(practice, badge_text, count=3)
                self.assertContains(practice, "1 / 11", count=2)
                self.assertContains(practice, "1 / 13", count=1)

    def test_today_recommends_next_interactive_exercise_after_all_13_lessons_done(self):
        for lesson in LESSONS:
            self.client.post(reverse(lesson.route) + "?phase=write", {"action": "finish"})

        for locale, cta, progress_text in (
            ("ru", "Открыть упражнение", "Выполнено 0 / 35"),
            ("pl", "Otwórz ćwiczenie", "Ukończono 0 / 35"),
            ("en", "Start exercise", "Completed 0 / 35"),
        ):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                today = self.client.get(reverse("home"))
                self.assertIsNone(today.context["study_state"]["next_lesson"])
                rec = today.context["study_state"]["next_interactive"]
                self.assertEqual(rec["lesson_id"], "cafe")
                self.assertFalse(rec["all_completed"])
                self.assertContains(today, 'data-today-interactive-cta')
                self.assertContains(today, f'href="{reverse("spanish-interactive-practice", args=["cafe"])}"')
                self.assertContains(today, cta)
                self.assertContains(today, progress_text)

        # Completing cafe advances Today recommendation to introductions.
        self.client.post(reverse("spanish-interactive-complete", args=["cafe", "phrase_builder"]))
        today_after_one = self.client.get(reverse("home"))
        self.assertEqual(today_after_one.context["study_state"]["next_interactive"]["lesson_id"], "introductions")

        # Completing all 13 interactive exercises switches CTA to Practice hub drill.
        for lesson_id, kind in self._all_interactive_pairs():
            self.client.post(reverse("spanish-interactive-complete", args=[lesson_id, kind]))
        today_all_done = self.client.get(reverse("home"))
        self.assertTrue(today_all_done.context["study_state"]["next_interactive"]["all_completed"])
        self.assertContains(today_all_done, 'href="/practice/?view=exercises#spanish-interactive"')

    def test_kind_route_resolves_explicitly_and_supports_multiple_exercises_per_lesson(self):
        # Every existing exercise resolves via both legacy /<lesson_id>/ and /<lesson_id>/<kind>/.
        for lesson_id, kind in self._all_interactive_pairs():
            with self.subTest(lesson_id=lesson_id, kind=kind):
                kind_url = reverse("spanish-interactive-practice-kind", args=[lesson_id, kind])
                res = self.client.get(kind_url)
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res.context["exercise_kind"], kind)
                self.assertEqual(self.client.post(kind_url, {"action": "finish"}).status_code, 405)

        self.assertEqual(self.client.get(reverse("spanish-interactive-practice-kind", args=["cafe", "roleplay"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("spanish-interactive-practice-kind", args=["cafe", "invalid"])).status_code, 404)

        # Add a second interactive exercise to "cafe" (listening_gap) alongside phrase_builder:
        # neither lookup, catalog, nor learn shortcuts shadow it!
        extra_gaps = {**spanish_listening_gap.EXERCISES, "cafe": (("leche", "limón", "agua"), 0)}
        with patch.dict(spanish_listening_gap.EXERCISES, extra_gaps, clear=True):
            legacy = self.client.get(reverse("spanish-interactive-practice", args=["cafe"]))
            self.assertEqual(legacy.status_code, 200)
            self.assertEqual(legacy.context["exercise_kind"], "phrase_builder")

            second = self.client.get(reverse("spanish-interactive-practice-kind", args=["cafe", "listening_gap"]))
            self.assertEqual(second.status_code, 200)
            self.assertEqual(second.context["exercise_kind"], "listening_gap")
            self.assertContains(second, "data-listening-gap")

            practice = self.client.get(reverse("practice-hub"))
            self.assertContains(practice, reverse("spanish-interactive-practice-kind", args=["cafe", "phrase_builder"]))
            self.assertContains(practice, reverse("spanish-interactive-practice-kind", args=["cafe", "listening_gap"]))

            learn = self.client.get(reverse("learn-hub"))
            cafe_row = next(row for row in learn.context["study_state"]["lessons"] if row["id"] == "cafe")
            self.assertEqual([s["kind"] for s in cafe_row["interactive_shortcuts"]], ["phrase_builder", "listening_gap"])
            self.assertContains(learn, reverse("spanish-interactive-practice-kind", args=["cafe", "listening_gap"]))

    @override_settings(SPANISH_SPACED_REVIEW_ENABLED=True)
    def test_vocab_save_toggle_spaced_review_1_3_7_14_and_lesson_count_isolation(self):
        cafe_url = reverse("spanish-cafe-pilot")
        toggle_url = reverse("spanish-vocab-toggle", args=["cafe", 1])
        review_url = reverse("spanish-vocab-review", args=["cafe", 1])

        # Verify localized Save buttons render on lesson page.
        for locale, save_label in (("ru", "Сохранить"), ("pl", "Zapisz"), ("en", "Save")):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                page = self.client.get(cafe_url)
                self.assertContains(page, f'action="{toggle_url}"')
                self.assertContains(page, save_label)
        self.client.cookies["django_language"] = "ru"

        # Invalid vocab index returns 404; external next target falls back safely.
        self.assertEqual(self.client.post(reverse("spanish-vocab-toggle", args=["cafe", 99])).status_code, 404)
        self.assertEqual(self.client.get(reverse("spanish-vocab-review", args=["cafe", 99])).status_code, 404)

        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY):
            saved = self.client.post(toggle_url, {"saved": "1", "next": "https://evil.example/phish"})
            self.assertRedirects(saved, f"{cafe_url}?ref=1", fetch_redirect_response=False)
            self.assertTrue(any(k.startswith(VOCAB_COOKIE) for k in saved.cookies))

            self.assertEqual(self.client.post(toggle_url, {"saved": "1"}).status_code, 302)

            # Reference details opens after toggle and shows saved state; lesson count stays 0 / 13!
            ref_page = self.client.get(f"{cafe_url}?ref=1")
            self.assertContains(ref_page, '<details class="study-answer study-reference" open>')
            self.assertContains(ref_page, "✓ Сохранено")
            self.assertContains(ref_page, 'aria-pressed="true" data-vocab-toggle="1"')

            practice = self.client.get(reverse("practice-hub"), {"view": "reviews"})
            self.assertEqual(practice.context["study_state"]["completed_count"], 0)
            self.assertEqual(practice.context["study_state"]["total_lessons"], 35)
            self.assertEqual([x["id"] for x in practice.context["study_state"]["upcoming_lessons"]], ["vocab-cafe-1"])
            self.assertContains(practice, "un café con leche")
            self.assertContains(practice, f'href="{review_url}"')

            # Cannot review early.
            self.assertEqual(self.client.post(review_url, {"action": "review_recalled"}).status_code, 400)

        # Advance through exact 1 -> 3 -> 7 -> 14 -> 14 -> hard (1) -> 3 spacing!
        today = DAY + timedelta(days=1)
        for action, days in (
            ("review_recalled", 3),
            ("review_recalled", 7),
            ("review_recalled", 14),
            ("review_recalled", 14),
            ("review_hard", 1),
            ("review_recalled", 3),
        ):
            with self.subTest(today=today, action=action), patch(
                "polskiflow.spanish_pilot.timezone.localdate", return_value=today
            ):
                today_page = self.client.get(reverse("home"))
                self.assertContains(today_page, "Повторить · 1")
                self.assertEqual(today_page.context["study_state"]["completed_count"], 0)

                review_screen = self.client.get(review_url)
                self.assertContains(review_screen, "un café con leche")
                self.assertContains(review_screen, "кофе с молоком")
                self.assertContains(review_screen, 'value="review_recalled"')
                self.assertContains(review_screen, 'value="review_hard"')

                next_due = today + timedelta(days=days)
                after = self.client.post(review_url, {"action": action}, follow=True)
                self.assertRedirects(after, reverse("practice-hub") + "?view=reviews")
                self.assertEqual(after.context["study_state"]["due_lessons"], [])
                self.assertEqual(after.context["study_state"]["upcoming_lessons"][0]["due"], next_due)
                self.assertEqual(after.context["study_state"]["completed_count"], 0)
                today = next_due

        # Toggle again unsaves the phrase and removes it from review queue.
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=today):
            unsaved = self.client.post(toggle_url, {"saved": "0", "next": f"{cafe_url}?phase=write"})
            self.assertRedirects(unsaved, f"{cafe_url}?phase=write&ref=1", fetch_redirect_response=False)
            practice_after = self.client.get(reverse("practice-hub"))
            self.assertEqual(practice_after.context["study_state"]["due_lessons"], [])
            self.assertEqual(practice_after.context["study_state"]["upcoming_lessons"], [])

    @override_settings(
        SPANISH_SPACED_REVIEW_ENABLED=True,
        STUDY_ACCOUNT_SYNC_ENABLED=True,
        SUPABASE_URL="https://project.invalid",
        SUPABASE_ANON_KEY="test-key",
    )
    def test_vocab_toggle_and_review_sync_with_supabase_and_fail_closed(self):
        vkey = vocab_storage_key("cafe", 0)
        rows = {}

        def fake_save(_token, _owner, _lang, lesson_id, today):
            rows[lesson_id] = StudyRow(lesson_id, due_on=today + timedelta(days=1))
            return rows[lesson_id]

        def fake_unsave(_token, _owner, _lang, lesson_id):
            rows[lesson_id] = StudyRow(lesson_id, due_on=None, last_reviewed_on=None)
            return True

        def fake_review(_token, _owner, _lang, lesson_id, today, rating=None):
            rows[lesson_id] = StudyRow(lesson_id, due_on=today + timedelta(days=3), last_reviewed_on=today)
            return rows[lesson_id]

        toggle_url = reverse("spanish-vocab-toggle", args=["cafe", 0])
        review_url = reverse("spanish-vocab-review", args=["cafe", 0])

        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY),
            patch("polskiflow.study_review_store.load_study_rows", side_effect=lambda *_: dict(rows)),
            patch("polskiflow.study_review_store.save_study_phrase", side_effect=fake_save) as save_mock,
            patch("polskiflow.study_review_store.unsave_study_phrase", side_effect=fake_unsave) as unsave_mock,
            patch("polskiflow.study_review_store.complete_study_review", side_effect=fake_review) as review_mock,
        ):
            self.assertEqual(self.client.post(toggle_url, {"saved": "1"}).status_code, 302)
            save_mock.assert_called_once_with("es", OWNER, "es", vkey, DAY)

            # New browser sees synced vocab review on due day.
            fresh = Client()
            fresh.cookies[ACCESS_COOKIE] = "es"
            due_day = DAY + timedelta(days=1)
            with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=due_day):
                res = fresh.post(review_url, {"action": "review_recalled"})
                self.assertRedirects(res, reverse("practice-hub") + "?view=reviews", fetch_redirect_response=False)
                review_mock.assert_called_once_with("es", OWNER, "es", vkey, due_day, rating="recalled")

            # Unsave clears remote schedule via PATCH helper.
            self.assertEqual(fresh.post(toggle_url, {"saved": "0"}).status_code, 302)
            unsave_mock.assert_called_once_with("es", OWNER, "es", vkey)
            self.assertEqual(fresh.get(reverse("practice-hub")).context["study_state"]["upcoming_lessons"], [])

        # Outage fails closed with 503 without mutating local state.
        with patch("polskiflow.study_review_store.load_study_rows", return_value=None):
            failed = self.client.post(toggle_url, {"saved": "1"})
            self.assertEqual(failed.status_code, 503)

    @override_settings(SUPABASE_URL="https://study.invalid/", SUPABASE_ANON_KEY="publishable")
    @patch("polskiflow.study_review_store.urlopen")
    def test_unsave_study_phrase_uses_owner_scoped_patch(self, urlopen):
        urlopen.return_value = io.BytesIO(json.dumps([{
            "user_id": OWNER, "study_language": "es", "lesson_id": "vocab-cafe-0",
            "completed_on": None, "due_on": None, "last_reviewed_on": None,
        }]).encode())
        self.assertTrue(store.unsave_study_phrase("token", OWNER, "es", "vocab-cafe-0"))
        req = urlopen.call_args.args[0]
        self.assertEqual(req.method, "PATCH")
        self.assertEqual(json.loads(req.data), {"due_on": None, "last_reviewed_on": None})
        self.assertEqual(req.headers["Prefer"], "return=representation")
        self.assertIsNone(store.unsave_study_phrase("token", OWNER, "es", "bad:key"))

    def test_interactive_completion_js_fires_csrf_post_on_success_only(self):
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = Path(__file__).resolve().with_name("test_spanish_interactive_completion.cjs")
        completed = subprocess.run([node, str(script)], capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, msg=completed.stderr or completed.stdout)
