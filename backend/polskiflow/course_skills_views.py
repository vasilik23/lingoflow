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
from polskiflow.study_mode import active_web_code


def _multicourse_skills(request: HttpRequest, course_code: str) -> tuple[str, list[dict]]:
    """Compute per-topic skill progress for ES, EN, and IT courses."""
    from django.conf import settings
    from polskiflow.study_review_store import load_study_rows

    rows = (
        load_study_rows(request.supabase_access_token, request.supabase_user.id, course_code)
        if settings.STUDY_ACCOUNT_SYNC_ENABLED
        else {}
    ) or {}
    completed_ids = {
        key for key, row in rows.items() if getattr(row, "completed_on", None) is not None
    }

    if course_code == "es":
        from polskiflow.spanish_lessons import LESSONS
        from polskiflow.spanish_level import spanish_level_preference

        selected_level = spanish_level_preference(request) or "A1"
        skills = []
        for lesson in LESSONS:
            if lesson.level != selected_level:
                continue
            done = lesson.id in completed_ids
            skills.append({
                "id": lesson.id,
                "title": lesson.localized()["title"],
                "minutes": 5,
                "percent": 100 if done else 0,
                "known": 1 if done else 0,
                "total": 1 if done else 0,
                "attempted": done,
                "href": reverse(lesson.route),
            })
        return selected_level, skills

    from polskiflow.english_course import ENGLISH_COURSE_ID, english_course
    from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_course
    from polskiflow.package_level import package_course_level

    selected_level = package_course_level(request, course_code) or "A1"
    is_pilot = course_code == ITALIAN_PILOT_ID
    course = italian_pilot_course() if is_pilot else english_course()
    skills = []
    for level_block in course.catalog.as_dict().get("levels", ()):
        if level_block.get("level") != selected_level:
            continue
        for topic in level_block.get("topics", ()):
            act_ids = [
                act["id"] for act in topic.get("activities", ())
                if act.get("id") in course.activities
            ]
            if not act_ids:
                continue
            total_act = len(act_ids)
            done_act = sum(1 for aid in act_ids if aid in completed_ids)
            next_aid = next((aid for aid in act_ids if aid not in completed_ids), act_ids[0])
            href = (
                reverse("italian-pilot-activity", args=(next_aid,))
                if is_pilot
                else reverse("package-course-lesson", args=(ENGLISH_COURSE_ID, next_aid))
            )
            skills.append({
                "id": topic["id"],
                "title": topic.get("title") or course.title_for(next_aid),
                "minutes": max(3, total_act * 2),
                "percent": round(done_act * 100 / total_act) if done_act else 0,
                "known": done_act,
                "total": total_act if done_act else 0,
                "attempted": done_act > 0,
                "href": href,
            })
    return selected_level, skills


@require_browser_user
@require_GET
def course_skills(request: HttpRequest) -> HttpResponse:
    course_code = active_web_code(request)
    if course_code != "pl":
        selected_level, skills = _multicourse_skills(request, course_code)
    else:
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
                known = int(result["cards_known"])
                total = int(result["cards_total"])
                percent = round(known / total * 100)
                attempted = True
            elif grammar_lesson["id"] in dashboard.all_completed_lesson_ids:
                known = 0
                total = 0
                percent = 100
                attempted = True
            else:
                known = 0
                total = 0
                percent = 0
                attempted = False
            skills.append({
                "id": grammar_lesson["id"],
                "title": topic["title"],
                "minutes": grammar_lesson.get("minutes", 5),
                "percent": percent,
                "known": known,
                "total": total,
                "attempted": attempted,
                "href": reverse("lesson", args=[grammar_lesson["id"]]),
            })
    attempted_below_perfect = [item for item in skills if item["attempted"] and item["percent"] < 100]
    unattempted_skills = [item for item in skills if not item["attempted"]]
    weakest_skill = (
        min(attempted_below_perfect, key=lambda item: item["percent"])
        if attempted_below_perfect
        else (unattempted_skills[0] if unattempted_skills else (skills[0] if skills else None))
    )
    from django.utils.translation import get_language
    ui_lang = (get_language() or "ru").split("-", 1)[0].lower()
    weakest_is_weak = bool(weakest_skill and weakest_skill["attempted"] and weakest_skill["percent"] < 70)
    weakest_reason = ""
    if weakest_skill:
        if weakest_skill["attempted"]:
            sample_total = weakest_skill["total"]
            sample_known = weakest_skill["known"]
            if sample_total:
                prelim_suffix = {
                    "en": " · preliminary",
                    "pl": " · wstępnie",
                }.get(ui_lang, " · предварительно") if sample_total < 10 else ""
                weakest_reason = {
                    "en": f"Accuracy {weakest_skill['percent']}% ({sample_known}/{sample_total} answers, 30d{prelim_suffix}) at {selected_level}",
                    "pl": f"Trafność {weakest_skill['percent']}% ({sample_known}/{sample_total} odp., 30 dni{prelim_suffix}) na poziomie {selected_level}",
                }.get(ui_lang, f"Точность {weakest_skill['percent']}% ({sample_known} из {sample_total} отв., 30 дн.{prelim_suffix}) в уровне {selected_level}")
            else:
                weakest_reason = {
                    "en": f"Accuracy {weakest_skill['percent']}% at {selected_level}",
                    "pl": f"Trafność {weakest_skill['percent']}% na poziomie {selected_level}",
                }.get(ui_lang, f"Точность {weakest_skill['percent']}% в уровне {selected_level}")
        else:
            weakest_reason = {
                "en": f"No data at {selected_level} yet — start with this skill",
                "pl": f"Brak danych dla poziomu {selected_level} — zacznij od tej umiejętności",
            }.get(ui_lang, f"Нет данных по уровню {selected_level} — начни с этого навыка")
    return render(
        request,
        "course_skills.html",
        {
            "selected_level": selected_level,
            "skills": skills,
            "weakest_skill": weakest_skill,
            "weakest_is_weak": weakest_is_weak,
            "weakest_reason": weakest_reason,
        },
    )
