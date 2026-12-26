from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_diagnostic import QUESTIONS, evaluate_spanish_diagnostic


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishDiagnosticTests(TestCase):
    def test_evaluation_recommends_a1_a2_b1_and_b2_accurately(self):
        all_wrong = {q.id: (q.correct + 1) % 3 for q in QUESTIONS}
        self.assertEqual(evaluate_spanish_diagnostic(all_wrong)["recommended_level"], "A1")

        a1_only = {**all_wrong, "q1": QUESTIONS[0].correct, "q2": QUESTIONS[1].correct}
        self.assertEqual(evaluate_spanish_diagnostic(a1_only)["recommended_level"], "A2")

        up_to_a2 = {**a1_only, "q3": QUESTIONS[2].correct, "q4": QUESTIONS[3].correct}
        self.assertEqual(evaluate_spanish_diagnostic(up_to_a2)["recommended_level"], "B1")

        all_right = {q.id: q.correct for q in QUESTIONS}
        res_b2 = evaluate_spanish_diagnostic(all_right)
        self.assertEqual(res_b2["recommended_level"], "B2")
        self.assertEqual(res_b2["score"], 8)

    def test_polish_user_redirects_to_polish_diagnostic(self):
        user = SupabaseUser("u-pl-diag", "pl@example.com", study_language="pl")
        self.client.cookies[ACCESS_COOKIE] = "token-pl"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            res = self.client.get(reverse("spanish-diagnostic"))
            self.assertRedirects(res, reverse("diagnostic"), fetch_redirect_response=False)

    def test_spanish_diagnostic_get_post_and_nav_link_across_locales(self):
        user = SupabaseUser("u-es-diag", "es@example.com", study_language="es")
        self.client.cookies[ACCESS_COOKIE] = "token-es"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            learn = self.client.get(reverse("learn-hub"))
            self.assertContains(learn, 'data-spanish-diagnostic-entry')

            for locale, heading, limitation in (
                ("ru", "Диагностика испанского", "Устную речь, аудирование и письмо тест не проверяет."),
                ("pl", "Diagnostyka hiszpańskiego", "Test nie sprawdza mówienia, rozumienia ze słuchu ani pisania."),
                ("en", "Spanish level check", "The test does not assess speaking, listening or writing."),
            ):
                with self.subTest(locale=locale):
                    self.client.cookies["django_language"] = locale
                    page = self.client.get(reverse("spanish-diagnostic"))
                    self.assertEqual(page.status_code, 200)
                    self.assertContains(page, heading)
                    self.assertContains(page, limitation, count=1)
                    self.assertContains(page, "data-spanish-diagnostic-form")
                    self.assertContains(page, "spanish-diagnostic.css")
                    self.assertContains(page, 'type="radio"', count=24)

            # Incomplete submission shows notice
            inc = self.client.post(reverse("spanish-diagnostic"), {"q1": str(QUESTIONS[0].correct)})
            self.assertEqual(inc.status_code, 200)
            self.assertContains(inc, "data-spanish-diagnostic-form")
            self.assertContains(inc, 'role="alert" tabindex="-1" data-scroll-feedback')
            self.assertContains(inc, 'href="#diagnostic-q2-0"')
            self.assertContains(inc, f'name="q1" value="{QUESTIONS[0].correct}" checked')
            for invalid in ("²", "9", "2" * 4301):
                malformed = self.client.post(reverse("spanish-diagnostic"), {"q1": invalid})
                self.assertContains(malformed, 'href="#diagnostic-q1-0"')
                self.assertNotContains(malformed, "data-spanish-diagnostic-result")

            # Complete submission recommends B2
            payload = {q.id: str(q.correct) for q in QUESTIONS}
            done = self.client.post(reverse("spanish-diagnostic"), payload)
            self.assertEqual(done.status_code, 200)
            self.assertContains(done, 'data-recommended-level="B2"')
            self.assertContains(done, 'name="study_language" value="es"')
            self.assertContains(done, 'name="level" value="B2"')
            self.assertContains(done, f'href="{reverse("learn-hub")}?level=B2"')
            self.assertContains(done, '<details class="study-answer spanish-diagnostic-review">')
            self.assertContains(done, '<summary>Review answers</summary>')
            self.assertContains(done, "The test does not assess speaking, listening or writing.", count=1)
            selected = self.client.get(f'{reverse("learn-hub")}?level=B2')
            self.assertEqual(selected.context["learn_level"], "B2")

    def test_learn_tabs_share_short_labels_and_preserve_course_reading_level(self):
        user = SupabaseUser("u-es-nav", "es@example.com", study_language="es")
        self.client.cookies[ACCESS_COOKIE] = "token-es"
        paths = {
            "course": reverse("learn-hub"),
            "reading": reverse("spanish-reading-library"),
            "level": reverse("spanish-diagnostic"),
        }
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            for locale, reading_label, level_label in (
                ("ru", "Чтение", "Уровень"),
                ("pl", "Czytanie", "Poziom"),
                ("en", "Reading", "Level check"),
            ):
                self.client.cookies["django_language"] = locale
                for tab, path in paths.items():
                    with self.subTest(locale=locale, tab=tab):
                        query = {"level": "A2"} if tab != "level" else {}
                        response = self.client.get(path, query)
                        self.assertContains(response, "spanish-learn.css")
                        nav = response.content.decode().split('class="learning-section-nav spanish-learn-tabs"', 1)[1]
                        nav = nav.split("</nav>", 1)[0]
                        self.assertEqual(nav.count("<a "), 3)
                        self.assertIn('data-course-learn-tabs="es"', nav)
                        self.assertIn('data-tab-layout="wrap"', nav)
                        suffix = "?level=A2" if tab != "level" else ""
                        self.assertIn(f'href="{path}{suffix}" aria-current="page"', nav)
                        self.assertEqual(nav.count('aria-current="page"'), 1)
                        self.assertIn(f'<span>{reading_label}</span>', nav)
                        self.assertIn(f'<span>{level_label}</span>', nav)
                        for entry in ("course", "reading"):
                            self.assertIn(f'href="{paths[entry]}{suffix}"', nav)
        pl_user = SupabaseUser("u-pl-nav", "pl@example.com", study_language="pl")
        with patch("polskiflow.auth.authenticate_access_token", return_value=pl_user):
            self.assertNotContains(self.client.get(reverse("learn-hub"), follow=True), "spanish-learn-tabs")
