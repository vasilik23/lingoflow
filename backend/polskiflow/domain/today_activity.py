"""Small course-scoped lesson handoff shared by Today's clients."""


def lesson_activity(course_id, activity_id):
    return {"course_id": course_id, "activity_id": activity_id}


def first_pending(lessons):
    remaining = [row for row in lessons if not row["completed"]]
    return next((row for row in remaining if row["progress_started"]), remaining[0] if remaining else None)


def mission_candidates(lessons, preferred_level):
    """Reuse the same recommendation order with either browser or account state."""
    unfinished = [lesson for lesson in lessons if not lesson["completed"]]
    if preferred_level:
        return [lesson for lesson in unfinished if lesson["level"] == preferred_level]
    for level in ("B2", "B1", "A2"):
        if any(lesson["progress_started"] and lesson["level"] == level for lesson in lessons):
            pending = [lesson for lesson in unfinished if lesson["level"] == level]
            if pending:
                return pending
    return unfinished
