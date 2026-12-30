from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from polskiflow.auth_views import require_browser_user
from polskiflow.catalog_search import search_active_course_catalog, search_learning_catalog
from polskiflow.lesson_bookmark_store import load_lesson_bookmarks
from polskiflow.progress_store import load_profile_level
from polskiflow.study_mode import active_web_code, preference_context


SEARCH_SCOPE = {
    "ru": ("Ищем по названиям и описаниям уроков и текстов этого курса.",
           "Ищем по названиям заданий этого курса."),
    "pl": ("Wyszukujemy po tytułach i opisach lekcji i tekstów w tym kursie.",
           "Wyszukujemy po tytułach zadań w tym kursie."),
    "en": ("Search lesson and reading titles and descriptions in this course.",
           "Search activity titles in this course."),
}


@require_browser_user
@require_GET
@never_cache
def global_search(request: HttpRequest) -> HttpResponse:
    raw_query = request.GET.get("q", "")
    level_filter = request.GET.get("level", "").strip().upper()
    if level_filter not in {"A1", "A2", "B1", "B2", "C1", "C2"}:
        level_filter = ""
    course_code = active_web_code(request)
    course_name = preference_context(request, selected=course_code, web=True)["selected"]["name"]
    scope = ""
    bookmarks = None
    preferred_level = ""
    if course_code == "pl":
        preferred_level = load_profile_level(request.supabase_access_token, request.supabase_user.id) or "A1"
        result = search_learning_catalog(
            raw_query, preferred_level=preferred_level, level_filter=level_filter
        )
        if result["lessons"]:
            bookmarks = load_lesson_bookmarks(
                request.supabase_access_token, request.supabase_user.id
            )
            for lesson in result["lessons"]:
                lesson["saved"] = lesson["id"] in (bookmarks or set())
    else:
        from polskiflow.package_level import package_course_level

        locale = (get_language() or "ru").split("-", 1)[0].lower()
        lesson_scope, activity_scope = SEARCH_SCOPE.get(locale, SEARCH_SCOPE["ru"])
        scope = lesson_scope if course_code == "es" else activity_scope
        preferred_level = package_course_level(request, course_code)
        result = search_active_course_catalog(course_code, raw_query)
        if level_filter:
            filtered_groups = []
            for group in result.get("groups", []):
                items = [
                    item for item in group.get("items", [])
                    if (item.get("level") or "").upper() == level_filter
                ]
                if items:
                    filtered_groups.append({**group, "items": items})
            result["groups"] = filtered_groups
            result["total"] = sum(len(g["items"]) for g in filtered_groups)

    return render(request, "search.html", {
        "search_result": result,
        "search_performed": len(result["query"]) >= 2,
        "search_course_name": course_name,
        "search_scope": scope,
        "search_level_filter": level_filter,
        "search_levels": ("A1", "A2", "B1", "B2", "C1", "C2") if course_code == "pl" else ("A1", "A2", "B1", "B2"),
        "selected_level": level_filter or preferred_level,
        "lesson_bookmarks_available": bookmarks is not None,
    })
