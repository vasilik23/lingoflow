from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress
from polskiflow.spanish_lessons import BY_ID


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishB1AndLevelProgressTests(TestCase):
    def test_spanish_b1_missions_and_readings_render_across_locales(self):
        user = SupabaseUser("u-es-b1", "b1@example.com", study_language="es")
        self.client.cookies[ACCESS_COOKIE] = "es-b1"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            learn = self.client.get(reverse("learn-hub"))
            self.assertEqual(learn.status_code, 200)
            self.assertNotContains(learn, 'data-spanish-learn-shelf="B1"')

            b1 = self.client.get(reverse("learn-hub"), {"level": "B1"})
            self.assertContains(b1, 'data-spanish-learn-shelf="B1"')
            self.assertNotContains(b1, 'data-spanish-learn-shelf="A1"')
            self.assertEqual(b1.context["learn_next"]["level"], "B1")
            self.assertContains(b1, 'href="/learn/es/reading/?level=B1"')
            for lesson_id in (
                "b1-job-interview",
                "b1-service-complaint",
                "b1-remote-work-debate",
                "b1-rental-contract",
                "b1-project-deadline",
                "b1-travel-insurance",
                "b1-bank-mortgage",
                "b1-doctor-specialist",
                "b1-car-rental",
                "b1-volunteer-community",
            ):
                with self.subTest(lesson_id=lesson_id):
                    lesson = BY_ID[lesson_id]
                    self.assertEqual(lesson.level, "B1")
                    res = self.client.get(reverse(lesson.route))
                    self.assertEqual(res.status_code, 200)
                    self.assertContains(res, f"{lesson_id}-normal.mp3")

            res_b1 = self.client.get("/learn/es/reading/?level=B1")
            self.assertEqual(res_b1.status_code, 200)
            self.assertEqual(len(res_b1.context["readings"]), 8)
            self.assertContains(res_b1, "Cambiar de sector a los treinta")
            self.assertContains(res_b1, "Moverse en bicicleta por la ciudad")
            self.assertContains(res_b1, "Compartir piso en otra ciudad")
            self.assertContains(res_b1, "Descansar de las pantallas")
            self.assertContains(res_b1, "Leer la letra pequeña antes de firmar")
            self.assertContains(res_b1, "Aprender y ayudar en el centro cívico")
            self.assertContains(res_b1, "Seguir las pautas después de la consulta")
            self.assertContains(res_b1, "Revisar el coche y la póliza antes de salir")

            b2 = self.client.get(reverse("learn-hub"), {"level": "B2"})
            self.assertContains(b2, 'data-spanish-learn-shelf="B2"')
            self.assertEqual(b2.context["learn_next"]["level"], "B2")
            self.assertContains(b2, 'href="/learn/es/reading/?level=B2"')
            for lesson_id in (
                "b2-budget-negotiation",
                "b2-policy-proposal",
                "b2-media-factcheck",
                "b2-team-conflict",
                "b2-customer-escalation",
                "b2-sustainability-report",
                "b2-ai-ethics",
                "b2-urban-mobility",
                "b2-consumer-rights",
                "b2-career-feedback",
            ):
                with self.subTest(lesson_id=lesson_id):
                    lesson = BY_ID[lesson_id]
                    self.assertEqual(lesson.level, "B2")
                    res = self.client.get(reverse(lesson.route))
                    self.assertEqual(res.status_code, 200)
                    self.assertContains(res, f"{lesson_id}-normal.mp3")

            res_b2 = self.client.get("/learn/es/reading/?level=B2")
            self.assertEqual(res_b2.status_code, 200)
            self.assertEqual(len(res_b2.context["readings"]), 8)
            self.assertContains(res_b2, "Algoritmos y decisiones cotidianas")
            self.assertContains(res_b2, "El reto del acceso a la vivienda")
            self.assertContains(res_b2, "Equipos de varias generaciones")
            self.assertContains(res_b2, "Transición energética en los barrios")
            self.assertContains(res_b2, "Calles peatonales y transporte nocturno")
            self.assertContains(res_b2, "Garantías, vales y reclamaciones")
            self.assertContains(res_b2, "Auditar algoritmos antes de usarlos")
            self.assertContains(res_b2, "Preparar la entrevista de desarrollo profesional")

            selected_text = res_b1.context["readings"][0]["url"]
            text_page = self.client.get(selected_text)
            self.assertContains(text_page, 'href="/learn/es/reading/?level=B1"')
            self.assertTrue(text_page.context["next_reading"]["url"].endswith("?level=B1"))
            self.assertContains(res_b1, 'href="/learn/?level=B1"')

            today_es = self.client.get(reverse("home"))
            self.assertEqual(today_es.status_code, 200)
            self.assertContains(today_es, "data-study-level-progress")

    def test_started_b1_takes_precedence_over_unfinished_a2(self):
        user = SupabaseUser("u-es-b1", "b1@example.com", study_language="es")
        self.client.cookies[ACCESS_COOKIE] = "es-b1"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            for lesson_id in ("a2-reschedule", "b1-job-interview"):
                lesson = BY_ID[lesson_id]
                path = reverse(lesson.route)
                self.assertRedirects(
                    self.client.post(path, {"action": "start", "answer": lesson.correct_answers[0]}),
                    path + "?phase=write",
                )
            today = self.client.get(reverse("home"))
            self.assertNotContains(today, 'data-study-course-picker')
            self.assertEqual(today.context["study_state"]["next_lesson"]["id"], "b1-job-interview")
            learn = self.client.get(reverse("learn-hub"))
            self.assertEqual(learn.context["learn_next"]["id"], "b1-job-interview")
            self.assertContains(learn, 'data-spanish-learn-shelf="B1"')

    def test_polish_today_renders_level_progress_bar_in_all_locales(self):
        user = SupabaseUser("u-pl-prog", "pl@example.com", study_language="pl")
        self.client.cookies[ACCESS_COOKIE] = "token-pl"
        dashboard = DashboardProgress(
            display_name="Anna",
            level="A1",
            streak_days=3,
            completed_lesson_ids=frozenset({"words"}),
            all_completed_lesson_ids=frozenset({"words", "grammar"}),
            available=True,
            recent_daily_completion_counts=(0,) * 25 + (1, 1, 1),
        )
        for lang, prefix in (("ru", "Уровень A1 · 2 из "), ("pl", "Poziom A1 · 2 z "), ("en", "Level A1 · 2 of ")):
            with (
                self.subTest(lang=lang),
                patch("polskiflow.auth.authenticate_access_token", return_value=user),
                patch("polskiflow.auth_views.load_today_snapshot", return_value=None),
                patch("polskiflow.auth_views.load_dashboard_progress", return_value=dashboard),
                patch("polskiflow.auth_views.load_personal_words", return_value=[]),
                patch("polskiflow.auth_views.load_latest_lesson_draft", return_value=None),
                patch("polskiflow.auth_views.load_mistakes", return_value=[]),
            ):
                self.client.cookies["django_language"] = lang
                res = self.client.get("/")
                self.assertEqual(res.status_code, 200)
                self.assertNotContains(res, "data-level-progress")
                self.assertNotContains(res, prefix)
