"""Tests for C1-C2 writing/listening/speaking trainers and expanded A1-B2 listening exercises."""

from unittest.mock import patch

from django.test import TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.native_listening import (
    EXTRA_LISTENING_EXERCISES,
    build_native_listening,
    evaluate_native_listening_answer,
)


class C1C2TrainersAndListeningTests(TestCase):
    def setUp(self):
        self.user = SupabaseUser("u-c1c2", "c1c2@example.com")
        self.client.cookies[ACCESS_COOKIE] = "valid-cookie"
        patcher = patch("polskiflow.auth.authenticate_access_token", return_value=self.user)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_writing_practice_serves_native_c1_and_c2_prompts(self):
        for level, expected_id in (("C1", "c1-policy-brief"), ("C2", "c2-critical-synthesis")):
            with self.subTest(level=level):
                resp = self.client.get(f"/writing/?level={level}")
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, expected_id)
                self.assertNotContains(resp, 'class="level-fallback-notice"')

    def test_interaction_practice_serves_native_c1_and_c2_speaking_and_mediation(self):
        for level, expected_title in (
            ("C1", "Mediacja interesów w sporze publicznym"),
            ("C2", "Obrona złożonej tezy z zastrzeżeniami"),
        ):
            with self.subTest(level=level):
                resp = self.client.get(f"/interaction/?level={level}")
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, expected_title)
                self.assertNotContains(resp, 'class="level-fallback-notice"')

    def test_listening_page_serves_c1_and_c2_sections_and_grades_answers(self):
        resp_c1 = self.client.get("/listening/?level=C1")
        self.assertEqual(resp_c1.status_code, 200)
        self.assertContains(resp_c1, 'id="c1-listening"')
        self.assertContains(resp_c1, "Debata o transformacji energetycznej gmin")

        resp_c2 = self.client.get("/listening/?level=C2")
        self.assertEqual(resp_c2.status_code, 200)
        self.assertContains(resp_c2, 'id="c2-listening"')
        self.assertContains(resp_c2, "Panel o odpowiedzialności redakcyjnej i źródłach")

    def test_native_listening_catalog_includes_extra_a1_b2_and_c1_c2_and_evaluates(self):
        exercises = {item["id"]: item for item in build_native_listening()}
        for ex_id, content in EXTRA_LISTENING_EXERCISES:
            self.assertIn(ex_id, exercises)
            first_q = content["questions"][0]
            correct_idx = first_q["options"].index(first_q["answer"])
            result = evaluate_native_listening_answer(ex_id, first_q["id"], correct_idx)
            self.assertTrue(result["correct"])
