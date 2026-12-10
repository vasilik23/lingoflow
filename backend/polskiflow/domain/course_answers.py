"""Resolve existing course content behind the course-scoped answer contract."""

from polskiflow.domain.choice_answers import InvalidChoice, grade_choice
from polskiflow.domain.native_lessons import NativeLessonError, evaluate_native_answer
from polskiflow.spanish_lessons import BY_ID, answer_feedback


def _evaluate_spanish_answer(activity_id: str, position: int, payload: dict) -> dict:
    mission = BY_ID.get(activity_id)
    if mission is None:
        raise NativeLessonError("lesson_not_found")
    if type(position) is not int or not 0 <= position < len(mission.choice_groups):
        raise NativeLessonError("invalid_position")
    if set(payload) != {"position", "selected_index"}:
        raise NativeLessonError("invalid_payload")

    correct_index = int(mission.correct_answers[position])
    try:
        correct = grade_choice(
            payload["selected_index"], option_count=len(mission.choice_groups[position]),
            correct_index=correct_index,
        )
    except InvalidChoice as error:
        raise NativeLessonError(str(error)) from error
    return {
        "correct": correct,
        "correct_index": correct_index,
        "explanation": answer_feedback(mission, ("start", "retry")[position]),
    }


COURSE_ANSWERERS = {"pl": evaluate_native_answer, "es": _evaluate_spanish_answer}


def evaluate_course_answer(course_id: str, activity_id: str, payload: dict) -> dict:
    evaluate = COURSE_ANSWERERS.get(course_id)
    if evaluate is None:
        raise NativeLessonError("lesson_not_found")
    return evaluate(activity_id, payload.get("position"), payload)
