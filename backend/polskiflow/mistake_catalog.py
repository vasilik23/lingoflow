"""One catalogue of reviewable questions for the Polish mistake queue."""

from polskiflow.learning.models import Question


def active_mistake_questions():
    return Question.objects.filter(
        is_active=True,
        lesson__is_active=True,
        lesson__topic__is_active=True,
        lesson__topic__course__is_active=True,
    )


def reviewable_mistake_prompts(rows, *, lesson_id="", prompts=()):
    """Return unique saved questions in queue order, excluding retired content."""
    keys = dict.fromkeys(
        (row["lesson_id"], row["question_position"])
        for row in rows or ()
        if isinstance(row, dict) and isinstance(row.get("lesson_id"), str)
        and type(row.get("question_position")) is int and row["question_position"] >= 0
        and (not lesson_id or row["lesson_id"] == lesson_id)
    )
    if not keys:
        return {}
    questions = active_mistake_questions().filter(
        lesson_id__in={item[0] for item in keys},
    )
    if prompts:
        questions = questions.filter(prompt__in=prompts)
    available = {
        (lesson_id, position): prompt
        for lesson_id, position, prompt in questions.values_list("lesson_id", "position", "prompt")
    }
    return {key: available[key] for key in keys if key in available}
