"""Native Today reads only owner-scoped Spanish lesson state."""

from polskiflow.domain.course_progress import spanish_due_keys
from polskiflow.domain.today_activity import first_pending, lesson_activity, mission_candidates
from polskiflow.spanish_lessons import BY_ID, LESSONS
from polskiflow.spanish_level import SPANISH_LEVELS


def spanish_today_snapshot(rows, preferred_level, today):
    level = preferred_level if preferred_level in SPANISH_LEVELS else ""
    missions = []
    for lesson in LESSONS:
        state = rows.get(lesson.id)
        # Saving a phrase for review does not complete the lesson. Native has
        # no browser draft; prior completions tell us whether this level was started.
        completed = bool(state and state.completed_on)
        missions.append({
            "id": lesson.id, "level": lesson.level, "completed": completed, "progress_started": completed,
        })
    selected = first_pending(mission_candidates(missions, level))
    if selected:
        lesson = BY_ID[selected["id"]]
        copy = lesson.localized()
        next_activity = {
            "id": lesson.id, "level": lesson.level, "title": copy["title"], "description": copy["summary"],
            "completed": False, "emoji": "", "plan_type": "lesson", "reinforcement_reason": None,
            "activity": lesson_activity("es", lesson.id),
        }
    else:
        next_activity = None
    return {
        "course_id": "es", "date": today.isoformat(), "level": level or (selected["level"] if selected else ""),
        "tasks": [next_activity] if next_activity else [],
        "due_review_count": len(spanish_due_keys(rows, today)),
        "completed_lesson_count": sum(mission["completed"] and (not level or mission["level"] == level)
                                      for mission in missions),
    }
