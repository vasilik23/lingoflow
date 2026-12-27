from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.error_drills import ERROR_BANK


def _user(lang="pl"):
    return SupabaseUser(id=f"user-{lang}-errors", email=f"{lang}@example.com", study_language=lang)


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
    ENGLISH_COURSE_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    SUPABASE_URL="https://example.supabase.co",
    SUPABASE_ANON_KEY="test-fixture",
)
class ErrorDrillsTests(TestCase):
    def _login(self, lang="pl"):
        self.client.cookies[ACCESS_COOKIE] = f"token-{lang}"
        p = patch("polskiflow.auth.authenticate_access_token", return_value=_user(lang))
        p.start()
        self.addCleanup(p.stop)
        return p

    def test_error_bank_has_twenty_items_per_level_across_all_courses(self):
        self.assertEqual(set(ERROR_BANK.keys()), {"pl", "es", "it-pilot", "en"})
        total = 0
        for course, levels in ERROR_BANK.items():
            expected_levels = {"A1", "A2", "B1", "B2", "C1", "C2"} if course == "pl" else {"A1", "A2", "B1", "B2"}
            self.assertEqual(set(levels.keys()), expected_levels, course)
            for lvl, items in levels.items():
                expected_count = 8 if lvl in {"C1", "C2"} else 20
                self.assertEqual(len(items), expected_count, f"{course}/{lvl}")
                total += len(items)
        self.assertEqual(total, 336)

    def test_error_trainer_get_and_post_across_all_courses(self):
        for lang in ("pl", "es", "it-pilot", "en"):
            with self.subTest(lang=lang), patch("polskiflow.error_drills.active_web_code", return_value=lang):
                self._login(lang)
                res = self.client.get(reverse("practice-errors") + "?level=A1")
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, "data-error-drill")
                questions = res.context["questions"]
                self.assertEqual(len(questions), 5)

                by_id = {q.id: q for q in ERROR_BANK[lang]["A1"]}
                payload = {"question_ids": [q["id"] for q in questions]}
                for q in questions:
                    payload[f"answer_{q['id']}"] = str(by_id[q["id"]].correct)
                post_res = self.client.post(reverse("practice-errors") + "?level=A1", payload)
                self.assertEqual(post_res.status_code, 200)
                self.assertContains(post_res, "data-error-results")
                self.assertEqual(post_res.context["score"], 5)
                self.assertEqual(post_res.context["total"], 5)

    def test_practice_hub_shows_error_trainer_tile(self):
        for lang in ("pl", "es", "it-pilot", "en"):
            with self.subTest(lang=lang), patch(
                "polskiflow.study_review_store.load_study_rows", return_value={}
            ), patch(
                "polskiflow.package_course_views.load_study_rows", return_value={}
            ), patch(
                "polskiflow.study_mode.active_web_code", return_value=lang
            ):
                self._login(lang)
                res = self.client.get(reverse("practice-hub"))
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, "data-practice-errors-link")
