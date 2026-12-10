from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser


def _user(lang="pl"):
    return SupabaseUser(id=f"user-{lang}-drills", email=f"{lang}@example.com", study_language=lang)


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    AUDIO_BASE_URL="https://audio.example.com",
)
class PracticeDrillsTests(TestCase):
    def _login(self, lang="pl"):
        self.client.cookies[ACCESS_COOKIE] = f"token-{lang}"
        return patch("polskiflow.auth.authenticate_access_token", return_value=_user(lang))

    def test_pairs_renders_five_pairs_for_polish_and_spanish_with_r2_audio(self):
        with self._login("pl"):
            res = self.client.get(reverse("practice-pairs") + "?level=A1")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-pairs-game")
            self.assertEqual(res.context["total_pairs"], 5)
            self.assertContains(res, "https://audio.example.com/polskiflow/audio/flashcards/")

        with self._login("es"):
            res = self.client.get(reverse("practice-pairs") + "?level=A1")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-pairs-game")
            self.assertEqual(res.context["total_pairs"], 5)
            self.assertContains(res, 'lang="es"')

    def test_shadowing_renders_r2_piper_audio_for_polish_and_spanish(self):
        with self._login("pl"):
            res = self.client.get(reverse("practice-shadowing") + "?level=B1")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-shadowing-player")
            self.assertEqual(len(res.context["items"]), 8)
            self.assertContains(res, "https://audio.example.com/polskiflow/audio/flashcards/")

        with self._login("es"):
            res = self.client.get(reverse("practice-shadowing") + "?level=A1")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-shadowing-player")
            self.assertEqual(len(res.context["items"]), 8)
            self.assertContains(res, "https://audio.example.com/polskiflow/audio/spanish/")

    def test_drills_use_the_course_profile_level_without_duplicate_controls(self):
        routes = ("practice-pairs", "practice-shadowing")
        for route in routes:
            with self.subTest(route=route), self._login("pl"), patch(
                "polskiflow.practice_drills.load_profile_level", return_value="B1"
            ):
                response = self.client.get(reverse(route))
                self.assertEqual(response.context["level"], "B1")
                self.assertContains(response, '<p class="eyebrow">B1</p>', count=1)
                self.assertNotContains(response, '<nav class="listening-level-switcher"')
                self.assertEqual(self.client.get(reverse(route) + "?level=A2").context["level"], "A2")
        user = SupabaseUser(id="es-profile", email="es@example.com", study_language="es", spanish_level="A2")
        with self._login("es"), patch("polskiflow.auth.authenticate_access_token", return_value=user):
            for route in routes:
                response = self.client.get(reverse(route))
                self.assertEqual(response.context["level"], "A2")
                self.assertContains(response, '<p class="eyebrow">A2</p>', count=1)
                self.assertNotContains(response, '<nav class="listening-level-switcher"')

    def test_practice_hub_links_pairs_and_shadowing_in_all_locales(self):
        for lang, pairs_label, shadow_label in (
            ("ru", "Пары", "Слушай и повторяй"),
            ("pl", "Pary", "Słuchaj i powtarzaj"),
            ("en", "Matching pairs", "Listen &amp; repeat"),
        ):
            self.client.cookies["django_language"] = lang
            with self._login("pl"), patch("polskiflow.auth_views.load_dashboard_progress") as mock_dash:
                mock_dash.return_value.level = "A1"
                mock_dash.return_value.available = True
                res = self.client.get(reverse("practice-hub"))
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, "data-practice-pairs-link")
                self.assertContains(res, "data-practice-shadowing-link")
                self.assertContains(res, pairs_label)
                self.assertContains(res, shadow_label)

            with self._login("es"), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
                res = self.client.get(reverse("practice-hub"))
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, "data-practice-pairs-link")
                self.assertContains(res, "data-practice-shadowing-link")
                self.assertContains(res, pairs_label)
                self.assertContains(res, shadow_label)
