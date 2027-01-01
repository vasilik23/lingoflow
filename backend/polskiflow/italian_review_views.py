"""Browser-only Italian recall on the existing course-scoped review store."""
from urllib.parse import urlencode

from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from polskiflow.api_views import _mutation_rate_limit
from polskiflow.auth_views import require_browser_user
from polskiflow.english_course import ENGLISH_COURSE_ID, english_course, english_course_enabled
from polskiflow.italian_phrase_cards import phrases_for, scheduled_phrases
from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_course, italian_web_selected
from polskiflow.study_mode import active_web_code
from polskiflow.study_review_store import complete_study_review, load_study_rows, save_study_phrase


_COPY = {
    "ru": (
        "Повторение фраз", "Сохраняй фразы после пройденных заданий, чтобы повторять их здесь.",
        "Вспомни фразу по-итальянски.", "Показать ответ", "Вспомнил", "Сложно · завтра", "На сегодня всё.",
        "Следующее повторение", "Фраза сохранена", "Не удалось загрузить повторение. Обнови страницу.",
        "Не удалось сохранить. Попробуй ещё раз.", "Попробовать ещё раз", "К практике", "Продолжить курс",
    ),
    "pl": (
        "Powtórka zwrotów", "Zapisuj zwroty po ukończeniu zadań, aby je tu powtarzać.",
        "Przypomnij sobie zwrot po włosku.", "Pokaż odpowiedź", "Pamiętam", "Trudne · jutro", "Na dziś to wszystko.",
        "Następna powtórka", "Zwrot zapisany", "Nie udało się wczytać powtórki. Odśwież stronę.",
        "Nie udało się zapisać. Spróbuj ponownie.", "Spróbuj ponownie", "Wróć do ćwiczeń", "Kontynuuj kurs",
    ),
    "en": (
        "Phrase review", "Save phrases after completing activities to review them here.",
        "Recall the phrase in Italian.", "Show answer", "Recalled", "Hard · tomorrow", "You’re done for today.",
        "Next review", "Phrase saved", "Couldn’t load your review. Refresh the page.",
        "Couldn’t save. Try again.", "Try again", "Back to practice", "Continue course",
    ),
}
_COPY_KEYS = ("title", "empty", "recall", "reveal", "reviewed", "hard", "done", "next", "saved",
              "load_error", "save_error", "retry", "back", "continue_course")


def _scope(request):
    code = active_web_code(request)
    if code == ENGLISH_COURSE_ID and english_course_enabled():
        return request.supabase_access_token, request.supabase_user.id, ENGLISH_COURSE_ID
    if not italian_web_selected(request):
        raise Http404
    return request.supabase_access_token, request.supabase_user.id, ITALIAN_PILOT_ID


def _active_course(course_id):
    return english_course() if course_id == ENGLISH_COURSE_ID else italian_pilot_course()


def _render(request, *, course_id=ITALIAN_PILOT_ID, rows=None, today=None, saved="", save_failed="", review_failed="", status=200):
    locale = (get_language() or "ru").split("-", 1)[0]
    copy = dict(zip(_COPY_KEYS, _COPY.get(locale, _COPY["en"]), strict=True))
    if course_id == ENGLISH_COURSE_ID:
        copy["recall"] = {
            "ru": "Вспомни фразу по-английски.",
            "pl": "Przypomnij sobie zwrot po angielsku.",
            "en": "Recall the phrase in English.",
        }.get(locale, "Recall the phrase in English.")
    from polskiflow.package_level import package_course_level

    course = _active_course(course_id)
    selected_level = package_course_level(request, course_id) or "A1"
    context = {
        "labels": copy, "unavailable": rows is None, "navigation_section_override": "practice",
        "course_id": course_id, "course_title": course.localized_title,
        "course_level": selected_level,
        "selected_level": selected_level,
        "lang_attr": "en" if course_id == ENGLISH_COURSE_ID else "it",
        "save_failed": save_failed, "review_failed": bool(review_failed),
    }
    phrases = phrases_for(course_id)
    if rows is not None:
        schedule = scheduled_phrases(rows, course_id)
        due = [(date, key) for date, key in schedule if date <= today]
        active = review_failed or (due[0][1] if due else "")
        if active:
            context.update(card=phrases[active], card_key=active, due_count=len(due))
        if schedule and not due:
            context["next_review"] = schedule[0][0]
        if saved in phrases and (row := rows.get(saved)) and row.completed_on and row.due_on:
            next_id = course.next_id(course.completed(rows, web=True), after=saved, web=True)
            if next_id:
                continue_url = (
                    reverse("package-course-lesson", args=(ENGLISH_COURSE_ID, next_id))
                    if course_id == ENGLISH_COURSE_ID
                    else reverse("italian-pilot-activity", args=(next_id,))
                )
            else:
                continue_url = reverse("learn-hub")
            context.update(saved_card=phrases[saved], saved_due=row.due_on, continue_url=continue_url)
    response = render(request, "italian_phrase_review.html", context, status=status)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@require_browser_user
def italian_phrase_review(request):
    scope = _scope(request)
    course_id = scope[2]
    if request.method == "POST" and (limited := _mutation_rate_limit(request, "answer")):
        response = _render(request, course_id=course_id, status=429)
        if retry_after := limited.headers.get("Retry-After"):
            response["Retry-After"] = retry_after
        return response
    rows = load_study_rows(*scope)
    if rows is None:
        return _render(request, course_id=course_id, status=503)
    today = timezone.localdate()
    if request.method != "POST":
        return _render(request, course_id=course_id, rows=rows, today=today, saved=request.GET.get("saved", ""))
    phrases = phrases_for(course_id)
    keys = request.POST.getlist("card")
    if len(keys) != 1 or keys[0] not in phrases:
        raise Http404
    key = keys[0]
    if not (row := rows.get(key)) or not row.completed_on or not row.due_on:
        raise Http404
    if row.due_on <= today:
        raw_rating = request.POST.get("rating", "").strip()
        rating = raw_rating if raw_rating in {"hard", "recalled"} else None
        updated = complete_study_review(*scope, key, today, rating=rating) if rating else complete_study_review(*scope, key, today)
        if not (updated and updated.lesson_id == key and updated.completed_on
                and updated.due_on and updated.due_on > today and updated.last_reviewed_on == today):
            return _render(request, course_id=course_id, rows=rows, today=today, review_failed=key, status=503)
    return redirect("english-phrase-review" if course_id == "en" else "italian-phrase-review")


@never_cache
@require_POST
@require_browser_user
def italian_phrase_save(request, activity_id):
    scope = _scope(request)
    course_id = scope[2]
    if activity_id not in phrases_for(course_id):
        raise Http404
    if limited := _mutation_rate_limit(request, "answer"):
        response = _render(request, course_id=course_id, save_failed=activity_id, status=429)
        if retry_after := limited.headers.get("Retry-After"):
            response["Retry-After"] = retry_after
        return response
    rows = load_study_rows(*scope)
    if rows is None:
        return _render(request, course_id=course_id, save_failed=activity_id, status=503)
    if not (row := rows.get(activity_id)) or not row.completed_on:
        raise Http404
    today = timezone.localdate()
    if not row.due_on:
        updated = save_study_phrase(*scope, activity_id, today)
        if not (updated and updated.lesson_id == activity_id and updated.completed_on and updated.due_on):
            return _render(request, course_id=course_id, rows=rows, today=today, save_failed=activity_id, status=503)
    review_route = "english-phrase-review" if course_id == "en" else "italian-phrase-review"
    return redirect(f'{reverse(review_route)}?{urlencode({"saved": activity_id})}')
