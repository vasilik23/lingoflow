"""Course skills map view matching mockup 09-Skills."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from polskiflow.auth_views import require_browser_user, select_cefr_level
from polskiflow.content import course_topics
from polskiflow.domain.lesson_followup import latest_completions
from polskiflow.progress_store import load_dashboard_progress


@require_browser_user
@require_GET
def course_skills(request: HttpRequest) -> HttpResponse:
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    dashboard = load_dashboard_progress(
        request.supabase_access_token, request.supabase_user.id, fallback_name
    )
    selected_level = select_cefr_level(request, dashboard.level)
    latest = latest_completions(
        dashboard.recent_completion_results or (), timezone.localdate()
    )
    skills = []
    for topic in course_topics():
        if topic["level"] != selected_level:
            continue
        grammar_lesson = next(
            (item for item in topic["lessons"] if item.get("kind") == "grammar"),
            topic["lessons"][0] if topic["lessons"] else None,
        )
        if not grammar_lesson:
            continue
        result = latest.get(grammar_lesson["id"])
        if result and result.get("cards_total"):
            percent = round(result["cards_known"] / result["cards_total"] * 100)
            attempted = True
        elif grammar_lesson["id"] in dashboard.all_completed_lesson_ids:
            percent = 100
            attempted = True
        else:
            percent = 0
            attempted = False
        skills.append({
            "id": grammar_lesson["id"],
            "title": topic["title"],
            "minutes": grammar_lesson.get("minutes", 5),
            "percent": percent,
            "attempted": attempted,
            "href": reverse("lesson", args=[grammar_lesson["id"]]),
        })
    attempted_skills = [item for item in skills if item["attempted"]]
    weakest_skill = (
        min(attempted_skills, key=lambda item: item["percent"])
        if attempted_skills
        else (skills[0] if skills else None)
    )
    weakest_reason = ""
    if weakest_skill:
        weakest_reason = (
            f"Точность {weakest_skill['percent']}% в уровне {selected_level}"
            if weakest_skill["attempted"]
            else f"Нет данных по уровню {selected_level} — начни с этого навыка"
        )
    return render(
        request,
        "course_skills.html",
        {
            "selected_level": selected_level,
            "skills": skills,
            "weakest_skill": weakest_skill,
            "weakest_reason": weakest_reason,
        },
    )
