"""Spanish interactive exercises: catalog, standalone views, and completion persistence."""

import json
from datetime import date
from urllib.parse import urlencode

from django.conf import settings
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from polskiflow.auth_views import require_browser_user
from polskiflow.course_navigation import ReadingOrigin
from polskiflow.spanish_lessons import BY_ID, LESSONS, interface_language, ui_copy
from polskiflow.spanish_listening_gap import listening_gap_context
from polskiflow.spanish_phrase_builder import phrase_builder_context
from polskiflow.spanish_roleplay import roleplay_context
from polskiflow.study_mode import active_code, learn_level_url

INTERACTIVE_COOKIE = "lingoflow_es_interactive"
INTERACTIVE_SALT = "lingoflow.es.interactive.v1"
INTERACTIVE_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
GUEST_INTERACTIVE_OWNER = "guest"

KINDS = (
    ("phrase_builder", "write", lambda lesson: phrase_builder_context(lesson.id, standalone=True)),
    ("listening_gap", "audio", listening_gap_context),
    ("roleplay", "speak", lambda lesson: roleplay_context(lesson.id)),
)
COPY = {
    "ru": {
        "back_to_result": "К итогам урока",
        "title": "Интерактивные упражнения",
        "summary": "Выбери короткое задание. Проходить урок заново не нужно.",
        "back": "К упражнениям", "back_to_learn": "К списку уроков", "full_lesson": "Открыть полный урок",
        "level_filter": "Уровень упражнения", "all_levels": "Все уровни",
        "unavailable": "Для этого упражнения нужен включённый JavaScript.",
        "position": "Задание {number} из {total} в этой группе",
        "next": "Следующее задание",
        "completed_badge": "Выполнено",
        "progress": "Выполнено {completed} / {total}",
        "today_eyebrow": "Интерактивная практика",
        "today_cta": "Открыть упражнение",
        "today_all_interactive_done": "Все интерактивные упражнения выполнены. Можно повторить любое в практике.",
        "today_practice_cta": "Открыть практику",
    },
    "pl": {
        "back_to_result": "Wróć do podsumowania lekcji",
        "title": "Ćwiczenia interaktywne",
        "summary": "Wybierz krótkie zadanie. Nie musisz powtarzać całej lekcji.",
        "back": "Wróć do ćwiczeń", "back_to_learn": "Wróć do listy lekcji", "full_lesson": "Otwórz całą lekcję",
        "level_filter": "Poziom ćwiczeń", "all_levels": "Wszystkie poziomy",
        "unavailable": "Do tego ćwiczenia potrzebna jest włączona obsługa JavaScript.",
        "position": "Ćwiczenie {number} z {total} w tej grupie",
        "next": "Następne ćwiczenie",
        "completed_badge": "Ukończono",
        "progress": "Ukończono {completed} / {total}",
        "today_eyebrow": "Ćwiczenia interaktywne",
        "today_cta": "Otwórz ćwiczenie",
        "today_all_interactive_done": "Wszystkie ćwiczenia interaktywne są ukończone. Możesz wrócić do dowolnego w ćwiczeniach.",
        "today_practice_cta": "Przejdź do ćwiczeń",
    },
    "en": {
        "back_to_result": "Back to lesson summary",
        "title": "Interactive exercises",
        "summary": "Pick a short exercise without retaking the lesson.",
        "back": "Back to exercises", "back_to_learn": "Back to lesson list", "full_lesson": "Open full lesson",
        "level_filter": "Exercise level", "all_levels": "All levels",
        "unavailable": "This exercise needs JavaScript to run.",
        "position": "Exercise {number} of {total} in this group",
        "next": "Next exercise",
        "completed_badge": "Completed",
        "progress": "Completed {completed} / {total}",
        "today_eyebrow": "Interactive practice",
        "today_cta": "Start exercise",
        "today_all_interactive_done": "All interactive exercises are completed. Replay any drill in Practice.",
        "today_practice_cta": "Go to Practice",
    },
}


def _copy():
    return COPY.get(interface_language(), COPY["ru"])


def normalize_kind(kind):
    if not isinstance(kind, str):
        return None
    normalized = kind.replace("-", "_")
    for key, _, _ in KINDS:
        if normalized == key:
            return key
    return None


def interactive_storage_key(lesson_id, kind):
    return f"int-{lesson_id}-{kind.replace('_', '-')}"


def _parse_day(value):
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _interactive_owner_key(request):
    if getattr(request, "supabase_user", None):
        from polskiflow.spanish_pilot import _owner_key
        return _owner_key(request)
    return GUEST_INTERACTIVE_OWNER


def _interactive_cookie_name(owner_key):
    return f"{INTERACTIVE_COOKIE}_{owner_key[:24]}"


def _valid_storage_keys():
    return {
        interactive_storage_key(lesson.id, key)
        for key, _, build in KINDS
        for lesson in LESSONS
        if build(lesson)
    }


def _read_interactive_local(request, owner_key):
    raw = request.get_signed_cookie(
        _interactive_cookie_name(owner_key),
        default="",
        salt=INTERACTIVE_SALT,
        max_age=INTERACTIVE_COOKIE_MAX_AGE,
    )
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    owner = payload.get("owner")
    if not isinstance(owner, str) or not constant_time_compare(owner, owner_key):
        return {}
    done = payload.get("done")
    if not isinstance(done, dict):
        return {}
    valid = _valid_storage_keys()
    result = {}
    for key, day_raw in done.items():
        if key in valid and (parsed := _parse_day(day_raw)):
            result[key] = parsed
    return result


def _write_interactive_local(response, owner_key, completed_map):
    payload = {
        "owner": owner_key,
        "done": {key: day.isoformat() for key, day in sorted(completed_map.items())},
    }
    response.set_signed_cookie(
        _interactive_cookie_name(owner_key),
        json.dumps(payload, separators=(",", ":")),
        salt=INTERACTIVE_SALT,
        max_age=INTERACTIVE_COOKIE_MAX_AGE,
        path="/",
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )
    return response


def completed_interactive_keys(request, remote=None):
    owner_key = _interactive_owner_key(request)
    done = set(_read_interactive_local(request, owner_key))
    if remote:
        valid = _valid_storage_keys()
        for storage_key, row in remote.items():
            if storage_key in valid and row.completed_on is not None:
                done.add(storage_key)
    return done


def _lesson_kinds(lesson):
    return [key for key, _, build in KINDS if build(lesson)]


def _practice_url(*, group="", level="", catalog_level=""):
    query = urlencode({key: value for key, value in (
        ("interactive", group), ("interactive_level", level), ("catalog_level", catalog_level),
    ) if value})
    suffix = f"?{query}" if query else "?view=exercises"
    return f'{reverse("practice-hub")}{suffix}#spanish-interactive'


def _exercise_url(lesson_id, level="", from_learn=False, kind="", explicit_kind=False, *, from_lesson=False):
    params = {}
    if level:
        params["interactive_level"] = level
    if from_lesson:
        params["from"] = "lesson"
    elif from_learn:
        params["from"] = "learn"
    suffix = "?" + urlencode(params) if params else ""
    lesson = BY_ID.get(lesson_id)
    use_kind = bool(kind) and (explicit_kind or (lesson is not None and len(_lesson_kinds(lesson)) > 1))
    if use_kind:
        return reverse("spanish-interactive-practice-kind", kwargs={"lesson_id": lesson_id, "kind": kind}) + suffix
    return reverse("spanish-interactive-practice", kwargs={"lesson_id": lesson_id}) + suffix


def _group_entries(build, level=""):
    return [
        (lesson, exercise) for lesson in LESSONS
        if (not level or lesson.level == level) and (exercise := build(lesson))
    ]


def attach_learn_shortcuts(lessons):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return
    shortcuts_by_lesson = {}
    for key, _, build in KINDS:
        for lesson, exercise in _group_entries(build):
            shortcuts_by_lesson.setdefault(lesson.id, []).append({
                "kind": key,
                "title": exercise["title"],
                "url": _exercise_url(lesson.id, lesson.level, from_learn=True, kind=key),
            })
    for row in lessons:
        items = shortcuts_by_lesson.get(row["id"])
        if items:
            row["interactive_shortcut"] = items[0]
            row["interactive_shortcuts"] = items


def next_lesson_drill(lesson, completed_keys):
    """Offer the first exercise for this lesson that is not already complete."""
    for key, icon, build in KINDS:
        if interactive_storage_key(lesson.id, key) in completed_keys:
            continue
        if exercise := build(lesson):
            return {
                "kind": key,
                "url": _exercise_url(lesson.id, kind=key, from_lesson=True),
                "title": exercise["title"],
                "icon": icon,
            }
    return None


def _sequence_context(entries, index, level, copy, from_learn=False, kind=""):
    next_lesson = entries[index + 1][0] if index + 1 < len(entries) else None
    return {
        "exercise_position": copy["position"].format(number=index + 1, total=len(entries)),
        "exercise_next_url": (
            _exercise_url(next_lesson.id, level, from_learn=from_learn, kind=kind) if next_lesson else ""
        ),
        "exercise_next_preview": (
            next_lesson.localized()["title"] if next_lesson else ""
        ),
    }


def interactive_catalog(open_group="", selected_level="", completed_keys=None):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return None
    completed_set = set(completed_keys or ())
    catalogue = [
        (key, icon, _group_entries(build))
        for key, icon, build in KINDS
    ]
    levels = sorted({lesson.level for _, _, entries in catalogue for lesson, _ in entries})
    selected_level = selected_level if selected_level in levels else ""
    copy = _copy()
    filters = [
        {"label": level or copy["all_levels"], "url": _practice_url(catalog_level=level or "all"),
         "current": level == selected_level}
        for level in ("", *levels)
    ]
    groups = []
    total_count = 0
    completed_count = 0
    for key, icon, entries in catalogue:
        entries = [
            (lesson, exercise) for lesson, exercise in entries
            if not selected_level or lesson.level == selected_level
        ]
        if entries:
            group_exercises = []
            group_completed = 0
            for lesson, _ in entries:
                is_done = interactive_storage_key(lesson.id, key) in completed_set
                if is_done:
                    group_completed += 1
                group_exercises.append({
                    "lesson_id": lesson.id,
                    "kind": key,
                    "title": lesson.localized()["title"],
                    "level": lesson.level,
                    "url": _exercise_url(lesson.id, selected_level, kind=key),
                    "completed": is_done,
                })
            total_count += len(group_exercises)
            completed_count += group_completed
            groups.append({
                "key": key,
                "icon": icon,
                "title": entries[0][1]["title"],
                "completed_count": group_completed,
                "total_count": len(group_exercises),
                "exercises": group_exercises,
            })
    if not groups:
        return None
    if not any(group["key"] == open_group for group in groups):
        open_group = ""
    for group in groups:
        group["open"] = group["key"] == open_group
    lesson_order = {lesson.id: index for index, lesson in enumerate(LESSONS)}
    quick_start = min(
        (
            {**exercise, "icon": group["icon"], "exercise_title": group["title"]}
            for group in groups
            for exercise in group["exercises"]
            if not exercise["completed"]
        ),
        key=lambda exercise: lesson_order[exercise["lesson_id"]],
        default=None,
    )
    return {
        **copy,
        "quick_start": quick_start,
        "open_group": open_group,
        "groups": groups,
        "filters": filters,
        "selected_level": selected_level,
        "completed_count": completed_count,
        "total_count": total_count,
        "progress_label": copy["progress"].format(completed=completed_count, total=total_count),
    }


def delayed_roleplay(lessons, completed_keys, *, today, level, exclude=()):
    """Practice the same situation in a short roleplay after its lesson."""
    from polskiflow.practical_repeat import PRACTICAL_LEVELS, in_repeat_window, scenario_link

    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return None
    candidates = []
    for row in lessons:
        if row["level"] not in PRACTICAL_LEVELS or (level and row["level"] != level):
            continue
        if not in_repeat_window(today, row["completed_on"]):
            continue
        if interactive_storage_key(row["id"], "roleplay") in completed_keys or not roleplay_context(row["id"]):
            continue
        url = _exercise_url(row["id"], kind="roleplay")
        if url not in exclude:
            candidates.append((row["completed_on"], row["id"], url, row))
    if not candidates:
        return None
    _, _, url, row = min(candidates)
    return scenario_link(row["title"], url, row["level"], interface_language())


def next_interactive_recommendation(completed_keys=None, *, level=""):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return None
    completed_set = set(completed_keys or ())
    all_exercises = [
        (lesson, key, icon, exercise)
        for lesson in LESSONS
        if not level or level == lesson.level
        for key, icon, build in KINDS
        if (exercise := build(lesson))
    ]
    if not all_exercises:
        return None
    total_count = len(all_exercises)
    completed_count = sum(
        1 for lesson, key, _, _ in all_exercises
        if interactive_storage_key(lesson.id, key) in completed_set
    )
    copy = _copy()
    progress_label = copy["progress"].format(completed=completed_count, total=total_count)
    pending = next(
        (
            item for item in all_exercises
            if interactive_storage_key(item[0].id, item[1]) not in completed_set
        ),
        None,
    )
    if pending is None:
        return {
            "icon": "target",
            "url": _practice_url(),
            "eyebrow": copy["today_eyebrow"],
            "summary": copy["today_all_interactive_done"],
            "cta": copy["today_practice_cta"],
            "completed_count": completed_count,
            "total_count": total_count,
            "progress_label": progress_label,
            "all_completed": True,
        }
    lesson, key, icon, exercise = pending
    return {
        "lesson_id": lesson.id,
        "kind": key,
        "icon": icon,
        "level": lesson.level,
        "lesson_title": lesson.localized()["title"],
        "exercise_title": exercise["title"],
        "url": _exercise_url(lesson.id, kind=key),
        "eyebrow": copy["today_eyebrow"],
        "cta": copy["today_cta"],
        "completed_count": completed_count,
        "total_count": total_count,
        "progress_label": progress_label,
        "all_completed": False,
    }


@never_cache
@require_safe
@require_browser_user
def spanish_interactive_practice(request, lesson_id, kind=None):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        raise Http404
    if active_code(request.supabase_user) != "es":
        return redirect("practice-hub")
    lesson = BY_ID.get(lesson_id)
    if not lesson:
        raise Http404
    target_kind = None
    if kind is not None:
        target_kind = normalize_kind(kind)
        if not target_kind:
            raise Http404
    origin = request.GET.get("from")
    from_lesson = origin == "lesson"
    from_learn = origin == "learn"
    level = lesson.level if from_lesson or from_learn or request.GET.get("interactive_level") == lesson.level else ""
    for key, icon, build_context in KINDS:
        if target_kind and key != target_kind:
            continue
        exercise = build_context(lesson)
        if exercise:
            entries = _group_entries(build_context, level)
            index = next(i for i, (entry, _) in enumerate(entries) if entry.id == lesson.id)
            copy = _copy()
            if from_lesson:
                back_url = reverse(lesson.route) + "?phase=done"
                back_label = copy["back_to_result"]
            elif from_learn:
                back_url = learn_level_url(lesson.level)
                back_label = copy["back_to_learn"]
            else:
                back_url = _practice_url(group=key, level=level)
                back_label = copy["back"]
            from polskiflow.spanish_reading import pending_lesson_reading, related_lesson_reading

            reading = (
                pending_lesson_reading(request, lesson.id, origin=ReadingOrigin("drill", lesson.id, key))
                if from_lesson else related_lesson_reading(lesson.id)
            )
            sequence = (
                {} if from_lesson and reading else
                _sequence_context(entries, index, level, copy, from_learn=from_learn, kind=key)
            )
            return render(request, "spanish_interactive_practice.html", {
                "related_reading": reading,
                "from_lesson_result": from_lesson,
                **sequence,
                key: exercise,
                "exercise_kind": key,
                "exercise_title": exercise["title"],
                "compact_drill_header": True,
                "exercise_heading": f'{exercise["title"]} · {lesson.level}',
                "exercise_icon": icon,
                "exercise_copy": copy,
                "exercise_back_url": back_url,
                "full_lesson_url": reverse(lesson.route) + "?resume=1",
                "exercise_back_label": back_label,
                "standalone_exercise": True,
                "lesson": lesson,
                "labels": lesson.localized(),
                "ui": ui_copy(lesson),
                "navigation_section_override": "learn" if from_lesson or from_learn else "practice",
            })
    raise Http404


@never_cache
@require_POST
def spanish_interactive_complete(request, lesson_id, kind):
    if not (settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS or settings.SPANISH_CAFE_PILOT_ENABLED):
        raise Http404
    user = getattr(request, "supabase_user", None)
    if (
        not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and (not user or str(user.id) not in settings.SPANISH_CAFE_PILOT_USERS)
    ):
        raise Http404
    lesson = BY_ID.get(lesson_id)
    kind_key = normalize_kind(kind)
    if not lesson or not kind_key:
        return JsonResponse({"ok": False}, status=404)
    build_context = next((build for key, _, build in KINDS if key == kind_key), None)
    if not build_context or not build_context(lesson):
        return JsonResponse({"ok": False}, status=404)

    storage_key = interactive_storage_key(lesson.id, kind_key)
    today = timezone.localdate()
    owner_key = _interactive_owner_key(request)
    local_done = _read_interactive_local(request, owner_key)
    local_done[storage_key] = local_done.get(storage_key) or today

    synced = False
    if user:
        from polskiflow.spanish_pilot import _store_key
        from polskiflow.study_review_store import finish_study_lesson

        key = _store_key(request)
        if key:
            saved = finish_study_lesson(*key, storage_key, today)
            synced = bool(saved and saved.completed_on)

    response = JsonResponse({
        "ok": True,
        "lesson_id": lesson.id,
        "kind": kind_key,
        "completed": True,
        "synced": synced,
    })
    return _write_interactive_local(response, owner_key, local_done)
