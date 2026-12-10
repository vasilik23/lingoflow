"""Portable post-lesson references, independent of the client and storage."""

from polskiflow.domain.today_activity import first_pending, lesson_activity


def material(course_id, activity_id, kind, title, *, repeat=False, **data):
    return {**lesson_activity(course_id, activity_id), "kind": kind, "title": title, "repeat": repeat, **data}


def continuation(course_id, activity_id, *, completed, next_material=None):
    return {
        "activity": lesson_activity(course_id, activity_id),
        "status": "completed" if completed else "incomplete",
        "next": next_material if completed else None,
    }


def next_mission_after(lesson, groups, preferred_level):
    levels = (preferred_level,) if preferred_level else (
        ("A1", "A2") if lesson.level == "A1" else (lesson.level,)
    )
    for level in levels:
        pending = first_pending(row for row in groups.get(level, ()) if row["id"] != lesson.id)
        if pending is not None:
            return pending
    return None
