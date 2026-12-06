"""Read-only access to the Spanish in-lesson exercises from the Practice hub."""

from urllib.parse import urlencode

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
        "back": "К упражнениям", "back_to_learn": "К списку уроков", "full_lesson": "Открыть полный урок", "level_filter": "Уровень упражнения", "all_levels": "Все уровни",
        "unavailable": "Для этого упражнения нужен включённый JavaScript.",
        "position": "Задание {number} из {total} в этой группе",
        "next": "Следующее задание", "next_preview": "Далее: {title}",
    },
    "pl": {
        "title": "Ćwiczenia interaktywne",
        "summary": "Wybierz krótkie zadanie. Nie musisz powtarzać całej lekcji.",
        "back": "Wróć do ćwiczeń", "back_to_learn": "Wróć do listy lekcji", "full_lesson": "Otwórz całą lekcję", "level_filter": "Poziom ćwiczeń", "all_levels": "Wszystkie poziomy",
        "unavailable": "Do tego ćwiczenia potrzebna jest włączona obsługa JavaScript.",
        "position": "Ćwiczenie {number} z {total} w tej grupie",
        "next": "Następne ćwiczenie", "next_preview": "Dalej: {title}",
    },
    "en": {
        "title": "Interactive exercises",
        "summary": "Pick a short exercise without retaking the lesson.",
        "back": "Back to exercises", "back_to_learn": "Back to lesson list", "full_lesson": "Open full lesson", "level_filter": "Exercise level", "all_levels": "All levels",
        "unavailable": "This exercise needs JavaScript to run.",
        "position": "Exercise {number} of {total} in this group",
        "next": "Next exercise", "next_preview": "Up next: {title}",
    },
}


def _copy():
    return COPY.get(interface_language(), COPY["ru"])


def _practice_url(*, group="", level=""):
    query = urlencode({key: value for key, value in (("interactive", group), ("interactive_level", level)) if value})
    suffix = f"?{query}" if query else ""
    return f'{reverse("practice-hub")}{suffix}#spanish-interactive'


def _exercise_url(lesson_id, level="", from_learn=False):
    params = {}
    if level:
        params["interactive_level"] = level
    if from_learn:
        params["from"] = "learn"
    suffix = "?" + urlencode(params) if params else ""
    return reverse("spanish-interactive-practice", kwargs={"lesson_id": lesson_id}) + suffix


def _group_entries(build, level=""):
    return [
        (lesson, exercise) for lesson in LESSONS
        if (not level or lesson.level == level) and (exercise := build(lesson))
    ]


def attach_learn_shortcuts(lessons):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return
    shortcuts = {}
    for _, _, build in KINDS:
        for lesson, exercise in _group_entries(build):
            shortcuts.setdefault(lesson.id, {
                "title": exercise["title"], "url": _exercise_url(lesson.id, lesson.level, from_learn=True),
            })
    for row in lessons:
        if row["id"] in shortcuts:
            row["interactive_shortcut"] = shortcuts[row["id"]]


def _sequence_context(entries, index, level, copy, from_learn=False):
    next_lesson = entries[index + 1][0] if index + 1 < len(entries) else None
    return {
        "exercise_position": copy["position"].format(number=index + 1, total=len(entries)),
        "exercise_next_url": _exercise_url(next_lesson.id, level, from_learn=from_learn) if next_lesson else "",
        "exercise_next_preview": copy["next_preview"].format(title=next_lesson.localized()["title"]) if next_lesson else "",
    }


def interactive_catalog(open_group="", selected_level=""):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return None
    catalogue = [
        (key, icon, _group_entries(build))
        for key, icon, build in KINDS
    ]
    levels = sorted({lesson.level for _, _, entries in catalogue for lesson, _ in entries})
    selected_level = selected_level if selected_level in levels else ""
    copy = _copy()
    filters = [
        {"label": level or copy["all_levels"], "url": _practice_url(level=level), "current": level == selected_level}
        for level in ("", *levels)
    ]
    groups = []
    for key, icon, entries in catalogue:
        entries = [(lesson, exercise) for lesson, exercise in entries if not selected_level or lesson.level == selected_level]
        if entries:
            groups.append({
                "key": key, "icon": icon, "title": entries[0][1]["title"],
                "exercises": [
                    {"title": lesson.localized()["title"], "level": lesson.level,
                     "url": _exercise_url(lesson.id, selected_level)}
                    for lesson, _ in entries
                ],
            })
    if not groups:
        return None
    if not any(group["key"] == open_group for group in groups):
        open_group = ""
    for group in groups:
        group["open"] = group["key"] == open_group or bool(selected_level and not open_group)
    return {**copy, "groups": groups, "filters": filters}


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
        from_learn = request.GET.get("from") == "learn"
        level = lesson.level if from_learn or request.GET.get("interactive_level") == lesson.level else ""
        for key, _, build_context in KINDS:
            exercise = build_context(lesson)
            if exercise:
                entries = _group_entries(build_context, level)
                index = next(i for i, (entry, _) in enumerate(entries) if entry.id == lesson.id)
                copy = _copy()
                back_url = (
                    f'{reverse("learn-hub")}#study-level-{lesson.level}'
                    if from_learn else _practice_url(group=key, level=level)
                )
                return render(request, "spanish_interactive_practice.html", {
                    **_sequence_context(entries, index, level, copy, from_learn=from_learn),
                    key: exercise,
                    "exercise_title": exercise["title"],
                    "exercise_copy": copy,
                    "exercise_back_url": back_url,
                    "full_lesson_url": reverse(lesson.route) + "?resume=1",
                    "exercise_back_label": copy["back_to_learn" if from_learn else "back"],
                    "standalone_exercise": True,
                    "lesson": lesson,
                    "labels": lesson.localized(),
                    "ui": ui_copy(lesson),
                    "navigation_section_override": "learn" if from_learn else "practice",
                })
    raise Http404
