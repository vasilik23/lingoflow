from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.translation import override

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.english_course import english_course
from polskiflow.study_languages import study_languages_context


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
)
class EnglishCourseTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = SupabaseUser("10000000-0000-4000-8000-000000000099", "en@example.test", study_language="en")
        self.client.cookies[ACCESS_COOKIE] = "tok-en"
        self.client.cookies["django_language"] = "ru"
        patcher = patch("polskiflow.auth.authenticate_access_token", return_value=self.user)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_english_a1_b2_package_is_registered_and_discoverable(self):
        pkg = english_course()
        self.assertIsNotNone(pkg)
        self.assertEqual(pkg.web_levels, ("A1", "A2", "B1", "B2"))
        self.assertEqual(len(pkg.activities), 368)
        with override("ru"):
            courses = {c["code"]: c for c in study_languages_context()["courses"]}
        self.assertIn("en", courses)
        self.assertEqual(courses["en"]["name"], "Английский")

    def test_english_learn_hub_and_activities_render_with_audio(self):
        with patch("polskiflow.package_course_views.load_study_rows", return_value={}):
            learn = self.client.get(reverse("learn-hub"))
        self.assertEqual(learn.status_code, 200)
        self.assertEqual([g["level"] for g in learn.context["level_groups"]], ["A1"])
        self.assertContains(learn, "Ключевая фраза: В кафе (A1)")
        self.assertNotContains(learn, "Ключевая фраза: Права потребителей (B2)")

        for activity_id in (
            "en-a1-cafe-reading",
            "en-a1-cafe-listening",
            "en-a1-cafe-phrase",
            "en-a1-cafe-writing",
            "en-a1-cafe-dialogue",
            "en-b2-sustainability-listening",
        ):
            with self.subTest(activity_id=activity_id), patch(
                "polskiflow.package_course_views.load_study_rows", return_value={}
            ):
                res = self.client.get(reverse("package-course-lesson", args=["en", activity_id]))
                self.assertEqual(res.status_code, 200)

    def test_english_word_decks_pairs_and_shadowing_work_across_a1_b2(self):
        words = self.client.get(reverse("word-decks"))
        self.assertEqual(words.status_code, 200)
        self.assertContains(words, "data-practice-pairs-link")
        self.assertContains(words, "data-practice-shadowing-link")

        deck = self.client.get(reverse("word-deck", args=("en", "a1", "cafe")))
        self.assertEqual(deck.status_code, 200)
        self.assertContains(deck, 'lang="en">menu')

        for level in ("A1", "A2", "B1", "B2"):
            with self.subTest(level=level):
                pairs_res = self.client.get(reverse("practice-pairs") + f"?level={level}")
                self.assertEqual(pairs_res.status_code, 200)
                self.assertEqual(pairs_res.context["study_lang"], "en")
                self.assertEqual(pairs_res.context["total_pairs"], 5)
                self.assertContains(pairs_res, "data:audio/mpeg;base64,")

                shadow_res = self.client.get(reverse("practice-shadowing") + f"?level={level}")
                self.assertEqual(shadow_res.status_code, 200)
                self.assertEqual(shadow_res.context["study_lang"], "en")
                self.assertEqual(len(shadow_res.context["items"]), 8)
                self.assertContains(shadow_res, "data:audio/mpeg;base64,")

    def test_english_level_setting_updates_words_drills_and_course(self):
        with patch("polskiflow.auth_views.load_profile_display_name", return_value="Ada"):
            settings_page = self.client.get(reverse("system-settings"))
            self.assertEqual(settings_page.status_code, 200)
            self.assertNotContains(settings_page, 'id="spanish-level-setting"')
        with patch("polskiflow.auth_views.update_study_language"):
            saved = self.client.post(
                reverse("study-language-preferences"),
                {"study_language": "en", "level": "B2"},
            )
        self.assertRedirects(saved, reverse("home"), fetch_redirect_response=False)
        words = self.client.get(reverse("word-decks"))
        self.assertEqual(words.context["selected_level"], "B2")
        self.assertEqual(self.client.get(reverse("practice-pairs")).context["level"], "B2")
        with patch("polskiflow.package_course_views.load_study_rows", return_value={}):
            learn = self.client.get(reverse("learn-hub"))
            today = self.client.get(reverse("home"))
            progress = self.client.get(reverse("learning-history"))
        opened = [g["level"] for g in learn.context["level_groups"] if g["open"]]
        self.assertEqual(opened, ["B2"])
        self.assertContains(today, "data-daily-word-training")
        self.assertContains(today, "data-study-today-primary")
        self.assertNotContains(today, "today-course-header")
        self.assertContains(progress, "compact-history-meter")
        self.assertContains(progress, "Твой прогресс · B2")
        self.assertContains(progress, "Общий результат · A1–B2")
        self.assertContains(progress, 'data-history-panel="week"')
        self.assertContains(progress, "Итог недели")
        self.assertContains(progress, 'data-history-panel="stats"')
        self.assertContains(progress, "Месячный обзор")
        self.assertContains(progress, "Ритм занятий")
        self.assertContains(progress, 'data-history-panel="journal"')
        self.assertContains(progress, "Завершённые занятия")

    def test_english_reading_tabs_topic_goals_and_practice_tiles(self):
        with (
            patch("polskiflow.package_course_views.load_study_rows", return_value={}),
            patch("polskiflow.italian_review_views.load_study_rows", return_value={}),
        ):
            learn = self.client.get(reverse("learn-hub"))
            reading = self.client.get(reverse("english-reading"))
            practice = self.client.get(reverse("practice-hub"))
            review = self.client.get(reverse("italian-phrase-review"))
        search_words = self.client.get(reverse("global-search") + "?q=coffee")
        search_reading = self.client.get(reverse("global-search") + "?q=кафе")
        self.assertEqual(learn.status_code, 200)
        self.assertContains(practice, reverse("english-reading"))
        self.assertContains(learn, "Заказать кофе, спросить счёт и уточнить детали заказа.")
        self.assertEqual(reading.status_code, 200)
        self.assertContains(reading, "Утренний заказ в кафе")
        self.assertNotContains(reading, "Зелёные коридоры в городе")
        self.assertEqual(practice.status_code, 200)
        self.assertNotContains(practice, "data-practice-pairs-link")
        self.assertNotContains(practice, "data-practice-shadowing-link")
        self.assertContains(practice, "data-practice-grammar-link")
        self.assertContains(practice, reverse("english-phrase-review"))
        self.assertEqual(review.status_code, 200)
        self.assertContains(review, 'data-course-id="en"')
        self.assertEqual(search_words.status_code, 200)
        self.assertContains(search_words, "Еда и напитки")
        self.assertEqual(search_reading.status_code, 200)
        self.assertContains(search_reading, "Утренний заказ в кафе")

        with patch("polskiflow.package_course_views.load_study_rows", return_value={}):
            reading_lesson = self.client.get(reverse("package-course-lesson", args=["en", "en-a1-cafe-text-reading"]))
        self.assertEqual(reading_lesson.status_code, 200)
        self.assertContains(reading_lesson, "en-a1-cafe-text-reading-normal.mp3")

        diag_get = self.client.get(reverse("english-diagnostic"))
        self.assertEqual(diag_get.status_code, 200)
        self.assertContains(diag_get, "Диагностика английского")
        self.assertNotContains(diag_get, "Диагностика испанского")
        self.assertContains(diag_get, "en_a1_1")
        with patch("polskiflow.package_diagnostic.active_web_code", return_value="it-pilot"):
            it_diag = self.client.get(reverse("italian-diagnostic"))
            self.assertEqual(it_diag.status_code, 200)
            self.assertContains(it_diag, "Диагностика итальянского")
            self.assertNotContains(it_diag, "Диагностика испанского")
        diag_post = self.client.post(reverse("english-diagnostic"), {
            "en_a1_1": "0", "en_a1_2": "0", "en_a2_1": "0", "en_a2_2": "0",
            "en_b1_1": "0", "en_b1_2": "0", "en_b2_1": "0", "en_b2_2": "0",
        })
        self.assertEqual(diag_post.status_code, 200)
        self.assertContains(diag_post, 'data-recommended-level="B2"')

        grammar_get = self.client.get(reverse("practice-grammar"))
        self.assertEqual(grammar_get.status_code, 200)
        self.assertContains(grammar_get, "data-grammar-form")
        q_ids = grammar_get.context["questions"]
        payload = {"question_ids": [q["id"] for q in q_ids]}
        for q in q_ids:
            payload[f"answer_{q['id']}"] = "0"
        grammar_post = self.client.post(reverse("practice-grammar"), payload)
        self.assertEqual(grammar_post.status_code, 200)
        self.assertContains(grammar_post, "5 / 5")

        order_get = self.client.get(reverse("practice-order"))
        self.assertEqual(order_get.status_code, 200)
        self.assertContains(order_get, "data-order-form")
        from polskiflow.order_drills import ORDER_BANK
        o_by_id = {item.id: item for item in ORDER_BANK["en"]["A1"]}
        o_qs = order_get.context["questions"]
        o_payload = {"question_ids": [q["id"] for q in o_qs]}
        for q in o_qs:
            o_payload[f"answer_{q['id']}"] = " ".join(o_by_id[q["id"]].tokens)
        order_post = self.client.post(reverse("practice-order"), o_payload)
        self.assertEqual(order_post.status_code, 200)
        self.assertContains(order_post, "5 / 5")

        tr_get = self.client.get(reverse("practice-translate"))
        self.assertEqual(tr_get.status_code, 200)
        self.assertContains(tr_get, "data-translate-form")
        from polskiflow.translate_drills import TRANSLATE_BANK
        t_by_id = {item.id: item for item in TRANSLATE_BANK["en"]["A1"]}
        t_qs = tr_get.context["questions"]
        t_payload = {"question_ids": [q["id"] for q in t_qs]}
        for q in t_qs:
            t_payload[f"answer_{q['id']}"] = t_by_id[q["id"]].answers[0]
        tr_post = self.client.post(reverse("practice-translate"), t_payload)
        self.assertEqual(tr_post.status_code, 200)
        self.assertContains(tr_post, "5 / 5")

        # Per-course level cookie isolation and return_to preservation on language switch
        from polskiflow.package_level import package_course_level
        with patch("polskiflow.auth_views.update_study_language"):
            switched_practice = self.client.post(
                reverse("study-language-preferences"),
                {"study_language": "en", "level": "B1", "return_to": reverse("practice-hub")},
            )
        self.assertRedirects(switched_practice, reverse("practice-hub"), fetch_redirect_response=False)
        req_en = self.client.request().wsgi_request
        req_en.supabase_user = self.user
        self.assertEqual(package_course_level(req_en, "en"), "B1")
        self.assertEqual(package_course_level(req_en, "it-pilot"), "A1")
