"""Resolve existing course content behind the course-scoped answer contract."""

from polskiflow.domain.choice_answers import InvalidChoice, grade_choice
from polskiflow.domain.native_lessons import NativeLessonError, evaluate_native_answer
from polskiflow.domain.phrase_order import InvalidPhraseOrder, grade_phrase_order
from polskiflow.spanish_lessons import BY_ID, answer_feedback

from polskiflow.spanish_phrase_builder import EXERCISES, phrase_builder_context

_PHRASE_PREFIX = "int-"
_PHRASE_SUFFIX = "-phrase-builder"


def is_spanish_phrase_activity(activity_id: str) -> bool:
    return activity_id.startswith(_PHRASE_PREFIX) and activity_id.endswith(_PHRASE_SUFFIX)


def _evaluate_spanish_phrase(activity_id: str, position: int, payload: dict) -> dict:
    lesson_id = activity_id[len(_PHRASE_PREFIX):-len(_PHRASE_SUFFIX)]
    if lesson_id not in BY_ID or lesson_id not in EXERCISES:
        raise NativeLessonError("lesson_not_found")
    if type(position) is not int or position != 0:
        raise NativeLessonError("invalid_position")
    if set(payload) != {"position", "token_order"}:
        raise NativeLessonError("invalid_payload")
    authored, display_order = EXERCISES[lesson_id]
    try:
        correct = grade_phrase_order([authored[i] for i in display_order], payload["token_order"], " ".join(authored))
    except InvalidPhraseOrder as error:
        raise NativeLessonError(str(error)) from error
    copy = phrase_builder_context(lesson_id, standalone=True)
    return {"correct": correct, "explanation": copy["correct" if correct else "wrong"]}


def _evaluate_spanish_answer(activity_id: str, position: int, payload: dict) -> dict:
    if is_spanish_phrase_activity(activity_id):
        return _evaluate_spanish_phrase(activity_id, position, payload)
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
