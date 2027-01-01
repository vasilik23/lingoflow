"""Authenticated web study mode. Preference is independent of interface locale."""

from urllib.parse import urlencode

from django.conf import settings
from django.core.signing import BadSignature
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.cache import add_never_cache_headers
from django.utils.translation import get_language

from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_allowed, italian_pilot_copy, italian_public_entry_enabled, italian_web_selected
from polskiflow.study_languages import study_languages_context

PREFERENCE_COPY = {
    "ru": {
        "level_error": "Не удалось сохранить уровень. Попробуй ещё раз.",
        "level_auto": "Без фиксированного уровня", "level_hint": "Уровень применяется к урокам, чтению и тренажёрам. Повторения доступны для всех уровней.",
        "level_saved": "Уровень сохранён.", "level_invalid": "Выбери A1, A2, B1, B2 или вариант без фиксированного уровня.",
        "level_done": "Этот уровень пройден.", "level_prefix": "Уровень:",
        "heading": "Язык обучения", "save": "Сохранить выбор",
        "hint": "Смена курса не меняет язык меню и не удаляет прогресс.",
        "spanish_level_check": "Проверить уровень",
        "italian_browser_hint": "Выбор итальянского сохраняется в этом браузере, а прогресс — в аккаунте.",
        "invalid": "Выбери доступный язык.", "error": "Не удалось сохранить выбор. Попробуй ещё раз.",
        "open_lesson": "Открыть урок", "back_to_lessons": "К урокам",
        "today": "Сегодня", "learn": "Учиться", "practice": "Практика",
        "start": "Начать урок", "continue": "Продолжить урок", "continue_level": "Продолжить", "review": "Повторить",
        "review_today": "Фразы к повторению", "next_lesson": "Следующий урок",
        "not_started": "Не начат", "in_progress": "В процессе", "completed": "Завершён",
        "review_empty": "Пока нечего повторять. Пройди урок и сохрани фразу.",
        "save_from_finished": "Сохранить фразу из пройденного урока",
        "review_clear": "На сегодня повторений нет", "more_reviews": "Остальные фразы",
        "upcoming_reviews": "Запланированные повторения", "open_drills": "К тренажёрам",
        "review_on": "Дата повторения", "all_done": "Все доступные уроки пройдены.",
        "review_unavailable": "Сохранённые повторения пока не загрузились. Попробуй обновить страницу.",
        "learn_progress_unavailable": "Прогресс пока не загрузился. Уроки можно открыть из списка.",
        "polish_route_title": "Это материал польского курса",
        "polish_route_body": "Сейчас активен другой язык. Чтобы открыть материал, переключись на польский.",
        "inactive_title": "Материал другого курса",
        "inactive_body": "Сейчас активен другой курс. Чтобы открыть этот материал, выбери нужный курс в настройках.",
        "change_course": "Выбрать курс",
        "open_polish": "Переключиться на польский", "stay": "Остаться в текущем курсе",
    },
    "pl": {
        "level_error": "Nie udało się zapisać poziomu. Spróbuj ponownie.",
        "level_auto": "Bez stałego poziomu", "level_hint": "Poziom dotyczy lekcji, czytania i ćwiczeń. Powtórki obejmują wszystkie poziomy.",
        "level_saved": "Poziom zapisany.", "level_invalid": "Wybierz A1, A2, B1, B2 lub opcję bez stałego poziomu.",
        "level_done": "Ten poziom jest ukończony.", "level_prefix": "Poziom:",
        "heading": "Język nauki", "save": "Zapisz wybór",
        "hint": "Zmiana kursu nie zmienia języka menu ani nie usuwa postępów.",
        "spanish_level_check": "Sprawdź poziom",
        "italian_browser_hint": "Wybór włoskiego jest zapisywany w tej przeglądarce, a postępy na koncie.",
        "invalid": "Wybierz dostępny język.", "error": "Nie udało się zapisać wyboru. Spróbuj ponownie.",
        "open_lesson": "Otwórz lekcję", "back_to_lessons": "Do lekcji",
        "today": "Dzisiaj", "learn": "Nauka", "practice": "Ćwiczenia",
        "start": "Zacznij lekcję", "continue": "Kontynuuj lekcję", "continue_level": "Kontynuuj", "review": "Powtórz",
        "review_today": "Zwroty do powtórki", "next_lesson": "Następna lekcja",
        "not_started": "Nie rozpoczęto", "in_progress": "W trakcie", "completed": "Ukończono",
        "review_empty": "Nie ma jeszcze powtórek. Ukończ lekcję i zapisz zwrot.",
        "save_from_finished": "Zapisz zwrot z ukończonej lekcji",
        "review_clear": "Na dziś nie ma powtórek", "more_reviews": "Pozostałe zwroty",
        "upcoming_reviews": "Zaplanowane powtórki", "open_drills": "Do ćwiczeń",
        "review_on": "Termin powtórki", "all_done": "Wszystkie dostępne lekcje są ukończone.",
        "review_unavailable": "Nie udało się wczytać powtórek. Spróbuj odświeżyć stronę.",
        "learn_progress_unavailable": "Nie udało się wczytać postępów. Nadal możesz otworzyć lekcje z listy.",
        "polish_route_title": "To materiał z kursu polskiego",
        "polish_route_body": "Uczysz się teraz innego języka. Przełącz się na polski, aby otworzyć ten materiał.",
        "inactive_title": "Materiał z innego kursu",
        "inactive_body": "Aktywny jest inny kurs. Żeby otworzyć ten materiał, wybierz odpowiedni kurs w ustawieniach.",
        "change_course": "Wybierz kurs",
        "open_polish": "Przełącz na polski", "stay": "Zostań w bieżącym kursie",
    },
    "en": {
        "level_error": "Could not save your level. Try again.",
        "level_auto": "No fixed level", "level_hint": "The level applies to lessons, reading and drills. Reviews include all levels.",
        "level_saved": "Level saved.", "level_invalid": "Choose A1, A2, B1, B2 or no fixed level.",
        "level_done": "This level is complete.", "level_prefix": "Level:",
        "heading": "Study language", "save": "Save choice",
        "hint": "Switching courses does not change the menu language or remove progress.",
        "spanish_level_check": "Check my level",
        "italian_browser_hint": "Your Italian course selection is saved in this browser; your progress is saved to your account.",
        "invalid": "Choose an available language.", "error": "Could not save your choice. Try again.",
        "open_lesson": "Open lesson", "back_to_lessons": "Back to lessons",
        "today": "Today", "learn": "Learn", "practice": "Practice",
        "start": "Start lesson", "continue": "Continue lesson", "continue_level": "Continue", "review": "Review",
        "review_today": "Phrases to review", "next_lesson": "Next lesson",
        "not_started": "Not started", "in_progress": "In progress", "completed": "Completed",
        "review_empty": "No reviews yet. Finish a lesson and save a phrase.",
        "save_from_finished": "Save a phrase from a finished lesson",
        "review_clear": "No reviews due today", "more_reviews": "More phrases",
        "upcoming_reviews": "Scheduled reviews", "open_drills": "Go to drills",
        "review_on": "Review date", "all_done": "You've finished all available lessons.",
        "review_unavailable": "Could not load your saved reviews. Try refreshing the page.",
        "learn_progress_unavailable": "Progress could not be loaded. You can still open lessons from the list.",
        "polish_route_title": "This material belongs to the Polish course",
        "polish_route_body": "Another study language is active. Switch to Polish to open this material.",
        "inactive_title": "Material from another course",
        "inactive_body": "Another course is active. To open this material, choose the right course in Settings.",
        "change_course": "Choose a course",
        "open_polish": "Switch to Polish", "stay": "Stay in your current course",
    },
}

SURFACES = {"home": "today", "learn-hub": "learn", "practice-hub": "practice"}
POLISH_BROWSER_ROUTES = frozenset({
    "course", "course-skills", "topic-journey", "daily-tasks", "learning-history", "learning-space",
    "lesson", "lesson-step", "lesson-note", "toggle-lesson-bookmark", "reading-library",
    "reader", "toggle-reading-bookmark", "add-dictionary-word", "news-library", "dictionary",
    "dictionary-practice", "dictionary-practice-step", "remove-dictionary-word",
    "saved-learning", "mistake-notebook", "mistake-practice", "lesson-notes", "delete-lesson-note",
    "collections", "create-collection", "collection-action", "remove-collection-item",
    "add-material-to-collection", "b1-exam-prep", "b1-training-run", "b1-weekly-mock",
    "b1-exam-simulation", "diagnostic", "placement-check", "b1-writing-history-save",
    "b1-exam-writing", "writing-practice", "interaction-practice", "listening-practice",
    "ai-writing-review", "ai-speech-transcribe", "ai-speech-review", "onboarding",
})

POLISH_RETURN_ROUTES = frozenset({
    "course", "course-skills", "topic-journey", "daily-tasks", "learning-history", "learning-space",
    "lesson", "reading-library", "reader", "news-library", "dictionary", "dictionary-practice",
    "saved-learning", "mistake-notebook", "mistake-practice", "lesson-notes",
    "collections", "collection-action", "b1-exam-prep", "b1-training-run", "b1-weekly-mock",
    "b1-exam-simulation", "diagnostic", "placement-check", "b1-exam-writing",
    "writing-practice", "interaction-practice", "listening-practice", "onboarding",
})


def learn_level_url(level):
    """Return to the course shelf, including the selected level without JavaScript."""
    query = urlencode({"level": level})
    return f"{reverse('learn-hub')}?{query}#study-level-{level}"


def enabled():
    return settings.STUDY_LANGUAGE_SWITCH_ENABLED


def available_codes():
    return {entry["code"] for entry in study_languages_context()["courses"]}


def active_code(user):
    value = getattr(user, "study_language", "pl")
    return value if enabled() and value in available_codes() else "pl"


def active_web_code(request):
    if italian_web_selected(request):
        return ITALIAN_PILOT_ID
    return active_code(getattr(request, "supabase_user", None))


def preference_context(request, *, selected=None, error="", web=False, signup=False):
    catalogue = study_languages_context()["courses"]
    italian_available = (web and italian_pilot_allowed(getattr(request, "supabase_user", None))
                         or signup and italian_public_entry_enabled())
    if italian_available:
        catalogue = [*catalogue, {
            "code": ITALIAN_PILOT_ID, "name": italian_pilot_copy()["title"],
            "level_range": "A1–B2", "route": "italian-pilot-home",
        }]
    locale = (get_language() or "ru").split("-", 1)[0]
    copy = PREFERENCE_COPY.get(locale, PREFERENCE_COPY["ru"])
    code = selected or (active_web_code(request) if web else active_code(getattr(request, "supabase_user", None)))
    selected_course = next((course for course in catalogue if course["code"] == code), catalogue[0])
    return {"copy": copy, "courses": catalogue, "selected": selected_course, "error": error,
            "italian_available": italian_available}


def study_mode_context(request):
    if not enabled() or not getattr(request, "supabase_user", None):
        return {}
    ctx = preference_context(request, web=True)
    code = ctx["selected"]["code"]
    selected_level = ""
    if code == "es":
        from polskiflow.spanish_level import spanish_level_preference

        selected_level = spanish_level_preference(request) or "A1"
    elif code in {"en", "it-pilot"}:
        from polskiflow.package_level import package_course_level

        selected_level = package_course_level(request, code) or "A1"
    ctx["selected_level"] = selected_level
    return {"study_mode": ctx}


def private(response):
    add_never_cache_headers(response)
    return response


# A local display preference, not part of course progress or account settings.
SPANISH_PRACTICE_TAB_COOKIE = "lingoflow_es_practice_tab"
_PRACTICE_TAB_AGE = 90 * 24 * 60 * 60
_PRACTICE_TABS = {"exercises", "reviews"}


def _spanish_practice_tab_salt(request):
    return f"lingoflow-es-practice-tab:{request.supabase_user.id}"


def _spanish_practice_tab(request):
    explicit = request.GET.get("view")
    if explicit is not None:
        return explicit if explicit in _PRACTICE_TABS else "exercises"
    # Legacy links may name the exercise group without an explicit view.
    if request.GET.get("interactive"):
        return "exercises"
    try:
        saved = request.get_signed_cookie(
            SPANISH_PRACTICE_TAB_COOKIE,
            salt=_spanish_practice_tab_salt(request),
            max_age=_PRACTICE_TAB_AGE,
            default="",
        )
    except BadSignature:
        saved = ""
    return saved if saved in _PRACTICE_TABS else "exercises"


def _remember_spanish_practice_tab(request):
    tab = request.GET.get("view")
    if request.method != "GET" or request.GET.get("remember_tab") != "1" or tab not in _PRACTICE_TABS:
        return None
    # Strip the click marker, so reload or sharing this URL won't rewrite the preference.
    query = {"view": tab}
    for key in ("catalog_level", "interactive_level"):
        level = request.GET.get(key, "")
        if level in {"all", "A1", "A2", "B1", "B2"}:
            query[key] = level
    response = private(redirect(f"{reverse('practice-hub')}?{urlencode(query)}"))
    response.set_signed_cookie(
        SPANISH_PRACTICE_TAB_COOKIE, tab, salt=_spanish_practice_tab_salt(request),
        max_age=_PRACTICE_TAB_AGE, path=reverse("practice-hub"),
        secure=settings.AUTH_COOKIE_SECURE, httponly=True, samesite="Lax",
    )
    return response


class StudyModeMiddleware:
    """Switch browser learning surfaces only. Existing native APIs are unchanged."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        course_code = active_web_code(request)
        if course_code == "pl":
            return None

        route = request.resolver_match.url_name
        safe_read = request.method in {"GET", "HEAD"}
        if course_code == "es" and route == "learning-history":
            return None
        if course_code == ITALIAN_PILOT_ID:
            surface = SURFACES.get(route) or ("progress" if route == "learning-history" else None)
            if surface and safe_read:
                from polskiflow.package_course_views import italian_pilot_surface

                return italian_pilot_surface(request, surface, selected=True)
            checkpoint_lang = request.resolver_match.kwargs.get("language")
            foreign_route = (
                route in {"package-course-lesson", "english-reading", "english-diagnostic", "english-phrase-review", "english-phrase-save"}
                or (route == "unit-checkpoint" and checkpoint_lang != ITALIAN_PILOT_ID)
                or bool(route and route.startswith("spanish-"))
            )
            if foreign_route:
                return private(render(
                    request, "study_mode_polish_link.html", {"inactive_study_route": True},
                    status=200 if safe_read else 409,
                ))
        if course_code == "es" and route and (
            route in {"english-reading", "english-diagnostic", "english-phrase-review", "english-phrase-save"}
            or (route == "unit-checkpoint" and request.resolver_match.kwargs.get("language") != "es")
        ):
            return private(render(
                request, "study_mode_polish_link.html", {"inactive_study_route": True},
                status=200 if safe_read else 409,
            ))
        if course_code == "en" and route and (
            (route == "unit-checkpoint" and request.resolver_match.kwargs.get("language") != "en")
            or route.startswith("spanish-")
        ):
            return private(render(
                request, "study_mode_polish_link.html", {"inactive_study_route": True},
                status=200 if safe_read else 409,
            ))
        package_surface_name = SURFACES.get(route) or ("progress" if route == "learning-history" else None)
        if package_surface_name and safe_read:
            from polskiflow.english_course import ENGLISH_COURSE_ID, english_course, english_course_enabled
            from polskiflow.package_courses import registered_package

            package = (
                english_course()
                if course_code == ENGLISH_COURSE_ID and english_course_enabled()
                else registered_package(course_code)
            )
            if package:
                from polskiflow.package_course_views import package_surface

                return private(package_surface(request, package, package_surface_name))
        if route in SURFACES and safe_read:
            interactive = None
            spanish_reading = None
            learn_level = ""
            learn_section = None
            learn_next = None
            practice_view = ""
            if course_code == "es":
                if SURFACES[route] == "practice":
                    if preference_response := _remember_spanish_practice_tab(request):
                        return preference_response
                from polskiflow.spanish_pilot import spanish_study_state
                state = spanish_study_state(request, include_synced_checkpoints=SURFACES[route] == "learn")
                if SURFACES[route] == "practice":
                    from polskiflow.spanish_interactive import completed_interactive_keys, interactive_catalog
                    practice_view = _spanish_practice_tab(request)
                    remote_rows = getattr(request, "_es_study_rows", None)
                    group = request.GET.get("interactive", "")
                    legacy_level = request.GET.get("interactive_level", "")
                    catalog_level = request.GET.get("catalog_level") or (legacy_level if group else "")
                    interactive = interactive_catalog(
                        group,
                        state.get("preferred_level") or catalog_level or legacy_level,
                        completed_keys=completed_interactive_keys(request, remote_rows),
                    )
                elif SURFACES[route] == "learn":
                    from polskiflow.spanish_interactive import attach_learn_shortcuts
                    from polskiflow.spanish_reading import learn_reading_summary
                    attach_learn_shortcuts(state["lessons"])
                    remote_rows = getattr(request, "_es_study_rows", None)
                    spanish_reading = learn_reading_summary(request, remote=remote_rows)
                    requested = request.GET.get("level", "").strip().upper()
                    sections = {section["level"]: section for section in state["level_sections"]}
                    learn_level = state.get("preferred_level") or (requested if requested in sections else "")
                    suggested = state["next_lesson"]
                    default_level = suggested["level"] if suggested else next(iter(sections), "")
                    learn_section = sections.get(learn_level or default_level)
                    if learn_section:
                        learn_next = learn_section["resume"] or next(
                            (row for row in learn_section["lessons"] if not row["completed"]), None,
                        )
            else:
                course = preference_context(request)["selected"]
                url = reverse(course["route"])
                lesson = {"title": course["name"], "summary": course["summary"], "url": url}
                state = {"lessons": [lesson], "next_lesson": lesson,
                         "due_lessons": [], "upcoming_lessons": []}
            return private(render(request, "study_mode_home.html", {
                "surface": SURFACES[route],
                "study_state": state,
                "interactive": interactive,
                "spanish_reading": spanish_reading,
                "learn_level": learn_level,
                "learn_section": learn_section,
                "learn_next": learn_next,
                "practice_view": practice_view,
            }))
        if route in SURFACES and not safe_read:
            return private(render(
                request, "study_mode_polish_link.html", {"inactive_study_route": True},
                status=409,
            ))
        if route in POLISH_BROWSER_ROUTES:
            return_to = request.get_full_path() if safe_read and route in POLISH_RETURN_ROUTES else ""
            return private(render(request, "study_mode_polish_link.html", {
                "polish_return_to": return_to,
            }, status=200 if safe_read else 409))
        return None
