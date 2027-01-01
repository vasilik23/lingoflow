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

    def test_pairs_never_offers_the_same_visible_translation_twice(self):
        pool = [
            {"id": 1, "term": "first", "translation": "Этот  ответ"},
            {"id": 2, "term": "second", "translation": "этот ответ"},
            {"id": 3, "term": "other", "translation": "Другой ответ"},
            {"id": 4, "term": "empty", "translation": " "},
        ]
        with self._login("es"), patch("polskiflow.practice_drills._spanish_pairs_pool", return_value=pool):
            response = self.client.get(reverse("practice-pairs"))
        self.assertEqual(response.context["total_pairs"], 2)
        self.assertEqual(len({card["id"] for card in response.context["left_cards"]} & {1, 2}), 1)
        self.assertContains(response, 'aria-pressed="false" data-pair-side=', count=4)

    def test_empty_drills_have_no_inert_game_controls(self):
        for route, pool_path, control in (
            ("practice-pairs", "_spanish_pairs_pool", '<div class="pairs-grid"'),
            ("practice-shadowing", "_spanish_shadowing_pool", '<button type="button" class="compact-button" data-shadowing-toggle'),
        ):
            with self.subTest(route=route), self._login("es"), patch("polskiflow.practice_drills." + pool_path, return_value=[]):
                response = self.client.get(reverse(route))
            self.assertContains(response, "На этом уровне пока нет заданий.")
            self.assertNotContains(response, control)

    def test_spanish_shadowing_hints_match_the_phrases_not_the_lesson_titles(self):
        with self._login("es"), patch("polskiflow.practice_drills.random.sample", side_effect=lambda pool, size: pool[:size]):
            response = self.client.get(reverse("practice-shadowing") + "?level=A1")
        self.assertEqual(response.context["items"][0]["translation"], "Как попросить кофе с молоком?")
        self.assertContains(response, 'id="shadowing-items-data" type="application/json"')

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
                res = self.client.get(reverse("word-decks"))
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, "data-practice-pairs-link")
                self.assertContains(res, "data-practice-shadowing-link")
                self.assertContains(res, pairs_label)
                self.assertContains(res, shadow_label)

            with self._login("es"), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
                res = self.client.get(reverse("word-decks"))
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, "data-practice-pairs-link")
                self.assertContains(res, "data-practice-shadowing-link")
                self.assertContains(res, pairs_label)
                self.assertContains(res, shadow_label)
                practice = self.client.get(reverse("practice-hub"))
                self.assertEqual(practice.status_code, 200)
                self.assertNotContains(practice, "data-practice-pairs-link")
                self.assertNotContains(practice, "data-practice-shadowing-link")

    def test_polish_b2_c1_c2_pairs_and_shadowing_work_with_audio(self):
        for level in ("B2", "C1", "C2"):
            with self.subTest(level=level), self._login("pl"), patch(
                "polskiflow.practice_drills.load_profile_level", return_value=level
            ):
                pairs_res = self.client.get(reverse("practice-pairs"))
                self.assertEqual(pairs_res.status_code, 200)
                self.assertEqual(pairs_res.context["level"], level)
                self.assertEqual(pairs_res.context["total_pairs"], 5)
                self.assertContains(pairs_res, "data-pairs-game")
                self.assertContains(pairs_res, "https://audio.example.com/polskiflow/audio/flashcards/")

                shadow_res = self.client.get(reverse("practice-shadowing"))
                self.assertEqual(shadow_res.status_code, 200)
                self.assertEqual(shadow_res.context["level"], level)
                self.assertEqual(len(shadow_res.context["items"]), 8)
                self.assertContains(shadow_res, 'id="shadowing-items-data" type="application/json"')
                self.assertContains(shadow_res, "https://audio.example.com/polskiflow/audio/flashcards/")

    @override_settings(
        ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
        STUDY_ACCOUNT_SYNC_ENABLED=True,
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_ANON_KEY="test-fixture",
    )
    def test_italian_pilot_pairs_and_shadowing_work_with_word_deck_audio(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "it@example.com", study_language="es")
        self.client.cookies[ACCESS_COOKIE] = "token-it"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            self.assertEqual(self.client.post(reverse("study-language-preferences"),
                                              {"study_language": "it-pilot"}).status_code, 302)
            words = self.client.get(reverse("word-decks"))
            self.assertContains(words, "data-practice-pairs-link")
            self.assertContains(words, "data-practice-shadowing-link")
            for level in ("A1", "A2", "B1", "B2"):
                with self.subTest(level=level):
                    pairs_res = self.client.get(reverse("practice-pairs") + f"?level={level}")
                    self.assertEqual(pairs_res.status_code, 200)
                    self.assertEqual(pairs_res.context["study_lang"], "it-pilot")
                    self.assertEqual(pairs_res.context["level"], level)
                    self.assertEqual(pairs_res.context["total_pairs"], 5)
                    self.assertContains(pairs_res, "data-pairs-game")
                    self.assertContains(pairs_res, "data:audio/mpeg;base64,")

                    shadow_res = self.client.get(reverse("practice-shadowing") + f"?level={level}")
                    self.assertEqual(shadow_res.status_code, 200)
                    self.assertEqual(shadow_res.context["study_lang"], "it-pilot")
                    self.assertEqual(shadow_res.context["level"], level)
                    self.assertEqual(len(shadow_res.context["items"]), 8)
                    self.assertContains(shadow_res, "data:audio/mpeg;base64,")
