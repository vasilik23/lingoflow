"""Read-only access to the Spanish in-lesson exercises from the Practice hub."""

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from polskiflow.auth_views import require_browser_user
from polskiflow.spanish_lessons import BY_ID, LESSONS, interface_language, ui_copy
from polskiflow.spanish_listening_gap import listening_gap_context
from polskiflow.spanish_phrase_builder import phrase_builder_context
from polskiflow.spanish_roleplay import roleplay_context
from polskiflow.study_mode import active_code

KINDS = (
    ("phrase_builder", "write", lambda lesson: phrase_builder_context(lesson.id, standalone=True)),
    ("listening_gap", "audio", listening_gap_context),
    ("roleplay", "speak", lambda lesson: roleplay_context(lesson.id)),
)
COPY = {
    "ru": {
        "title": "Интерактивные упражнения",
        "summary": "Выбери короткое задание. Проходить урок заново не нужно.",
        "back": "К упражнениям",
        "unavailable": "Для этого упражнения нужен включённый JavaScript.",
    },
    "pl": {
        "title": "Ćwiczenia interaktywne",
        "summary": "Wybierz krótkie zadanie. Nie musisz powtarzać całej lekcji.",
        "back": "Wróć do ćwiczeń",
        "unavailable": "Do tego ćwiczenia potrzebna jest włączona obsługa JavaScript.",
    },
    "en": {
        "title": "Interactive exercises",
        "summary": "Pick a short exercise without retaking the lesson.",
        "back": "Back to exercises",
        "unavailable": "This exercise needs JavaScript to run.",
    },
}


def _copy():
    return COPY.get(interface_language(), COPY["ru"])


def interactive_catalog(open_group=''):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return None
    groups = []
    for key, icon, build_context in KINDS:
        exercise_rows = []
        for lesson in LESSONS:
            exercise = build_context(lesson)
            if exercise:
                exercise_rows.append({
                    "title": lesson.localized()["title"],
                    "type": exercise["title"],
                    "level": lesson.level,
                    "url": reverse("spanish-interactive-practice", kwargs={"lesson_id": lesson.id}),
                })
        if exercise_rows:
            groups.append({
                "icon": icon, "title": exercise_rows[0]["type"], "exercises": exercise_rows,
                "open": key == open_group,
            })
    return {**_copy(), "groups": groups} if groups else None


@never_cache
@require_safe
@require_browser_user
def spanish_interactive_practice(request, lesson_id):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        raise Http404
    if active_code(request.supabase_user) != "es":
        return redirect("practice-hub")
    lesson = BY_ID.get(lesson_id)
    if lesson:
        for key, _, build_context in KINDS:
            exercise = build_context(lesson)
            if exercise:
                return render(request, "spanish_interactive_practice.html", {
                    key: exercise,
                    "exercise_title": exercise["title"],
                    "exercise_copy": _copy(),
                    "exercise_back_url": f'{reverse("practice-hub")}?interactive={key}#spanish-interactive',
                    "standalone_exercise": True,
                    "lesson": lesson,
                    "labels": lesson.localized(),
                    "ui": ui_copy(lesson),
                    "navigation_section_override": "practice",
                })
    raise Http404
