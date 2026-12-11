from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_mistakes import MISTAKE_COOKIE, mistake_key
from polskiflow.spanish_reading import BY_ID


def _es_user(uid="user-es-mistakes"):
    return SupabaseUser(id=uid, email=f"{uid}@example.com", study_language="es")


def _pl_user():
    return SupabaseUser(id="user-pl-mistakes", email="pl@example.com", study_language="pl")


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    SUPABASE_URL="https://example.supabase.co",
    SUPABASE_ANON_KEY="anon-key",
)
class SpanishMistakesTests(TestCase):
    def _login(self, user):
        self.client.cookies[ACCESS_COOKIE] = "token-es-mistakes"
        return patch("polskiflow.auth.authenticate_access_token", return_value=user)

    def test_reading_wrong_answer_adds_to_mistake_queue_and_surfaces_on_today_and_practice(self):
        reading = BY_ID["a1-mercado"]
        q0, q1 = reading.questions[0], reading.questions[1]
        wrong_0 = (q0.correct + 1) % len(q0.options)
        post_data = {f"q_{q.id}": str(q.correct) for q in reading.questions}
        post_data[f"q_{q0.id}"] = str(wrong_0)

        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
            res = self.client.post(f"/learn/es/reading/{reading.id}/", post_data)
            self.assertEqual(res.status_code, 200)
            self.assertIn(MISTAKE_COOKIE, self.client.cookies)

            today = self.client.get("/")
            self.assertEqual(today.status_code, 200)
            self.assertContains(today, "data-study-mistakes")
            self.assertContains(today, "Ошибки в чтении · 1")

            drills = self.client.get("/practice/")
            self.assertNotContains(drills, "data-spanish-practice-mistakes")
            practice = self.client.get("/practice/?view=reviews")
            self.assertNotContains(practice, "data-practice-pairs-link")
            self.assertNotContains(practice, "data-practice-shadowing-link")
            self.assertEqual(practice.status_code, 200)
            self.assertContains(practice, "data-spanish-practice-mistakes")
            self.assertContains(practice, "Ошибки в чтении · 1")

            # Practice mistake screen shows the wrong question
            page = self.client.get(reverse("spanish-mistakes"))
            self.assertEqual(page.status_code, 200)
            self.assertContains(page, "data-es-mistake-card")
            self.assertContains(page, q0.prompt["ru"])
            self.assertContains(page, 'href="/practice/?view=reviews"')
            self.assertEqual(self.client.get("/practice/").context["practice_view"], "exercises")

            # Wrong answer keeps it in the queue
            wrong_post = self.client.post(reverse("spanish-mistakes"), {
                "mistake_key": mistake_key(reading.id, q0.id),
                "choice": str(wrong_0),
            })
            self.assertEqual(wrong_post.status_code, 200)
            self.assertContains(wrong_post, "data-es-mistake-feedback")
            self.assertContains(wrong_post, "Пока неверно")
            self.assertContains(wrong_post, "data-es-mistake-card")

            # Correct answer removes it from the queue
            right_post = self.client.post(reverse("spanish-mistakes"), {
                "mistake_key": mistake_key(reading.id, q0.id),
                "choice": str(q0.correct),
            })
            self.assertEqual(right_post.status_code, 200)
            self.assertContains(right_post, "Исправлено")
            self.assertContains(right_post, "data-es-mistakes-empty")

            # Today no longer shows mistake banner
            today_after = self.client.get("/")
            self.assertNotContains(today_after, "data-study-mistakes")

    def test_mistake_queue_is_owner_scoped_localized_and_redirects_polish(self):
        reading = BY_ID["a1-mercado"]
        q0 = reading.questions[0]
        wrong_0 = (q0.correct + 1) % len(q0.options)
        post_data = {f"q_{q.id}": str(q.correct) for q in reading.questions}
        post_data[f"q_{q0.id}"] = str(wrong_0)

        with self._login(_es_user("owner-a")), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
            self.client.post(f"/learn/es/reading/{reading.id}/", post_data)
            for lang, expected_title in (("ru", "Ошибки в чтении"), ("pl", "Błędy w czytaniu"), ("en", "Reading mistakes")):
                with self.subTest(lang=lang):
                    self.client.cookies["django_language"] = lang
                    res = self.client.get(reverse("spanish-mistakes"))
                    self.assertEqual(res.status_code, 200)
                    self.assertContains(res, expected_title)
                    self.assertContains(res, q0.prompt[lang])

        # Different user cannot read owner-a's cookie
        with self._login(_es_user("owner-b")), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
            res = self.client.get(reverse("spanish-mistakes"))
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-es-mistakes-empty")

        # Polish mode redirects to practice-hub
        with self._login(_pl_user()):
            res = self.client.get(reverse("spanish-mistakes"))
            self.assertRedirects(res, "/practice/", fetch_redirect_response=False)

    def test_mistakes_sync_to_supabase_study_lesson_state_across_devices(self):
        from datetime import date
        from polskiflow.spanish_mistakes import mistake_storage_id
        from polskiflow.spanish_reading import READINGS
        from polskiflow.study_review_store import StudyRow, _LESSON

        for reading in READINGS:
            for q in reading.questions:
                sid = mistake_storage_id(reading.id, q.id)
                self.assertRegex(sid, f"^{_LESSON.pattern}$")

        reading = BY_ID["a1-mercado"]
        q0 = reading.questions[0]
        sid = mistake_storage_id(reading.id, q0.id)
        synced_rows = {sid: StudyRow(lesson_id=sid, completed_on=date(2026, 12, 9), due_on=date(2026, 12, 9))}

        # Fresh browser (no cookie) sees the mistake from Supabase study_lesson_state
        with (
            self._login(_es_user("sync-user")),
            patch("polskiflow.study_review_store.load_study_rows", return_value=synced_rows),
            patch("polskiflow.study_review_store.unsave_study_phrase", return_value=True) as mock_unsave,
        ):
            res = self.client.get(reverse("spanish-mistakes"))
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-es-mistake-card")
            self.assertContains(res, q0.prompt["ru"])

            fixed = self.client.post(reverse("spanish-mistakes"), {
                "mistake_key": mistake_key(reading.id, q0.id),
                "choice": str(q0.correct),
            })
            self.assertEqual(fixed.status_code, 200)
            self.assertContains(fixed, "data-es-mistakes-empty")
            mock_unsave.assert_called_once()
            self.assertEqual(mock_unsave.call_args.args[-1], sid)
