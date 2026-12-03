"""Pure selection logic for a learner's daily plan."""

from datetime import date

from polskiflow.domain.dictionary_review import is_review_due, is_reviewable_word
from polskiflow.domain.lesson_skills import lesson_skill
from polskiflow.domain.lesson_followup import latest_completions, recheck_date, RECHECK_THRESHOLD_PERCENT


DAILY_TASK_LIMIT = 4
DAILY_TIME_MODES = (10, 15, 30)
DICTIONARY_REVIEW_ID = "dictionary-practice"


def build_daily_plan(
    lessons: list[dict],
    *,
    level: str,
    completed_all_time: frozenset[str],
    completed_today: frozenset[str],
    personal_words: list[dict] | None,
    today: date,
    daily_task_limit: int = DAILY_TASK_LIMIT,
    recent_completion_results: tuple[dict, ...] = (),
    time_budget_minutes: int | None = None,
) -> list[dict]:
    """Choose the next lessons and, when useful, an SM-2 review."""

    level_lessons = [lesson for lesson in lessons if lesson.get("level") == level]
    candidates = level_lessons or lessons
    completed_in_plan = [
        lesson for lesson in candidates if lesson["id"] in completed_today
    ]
    unfinished = [
        lesson
        for lesson in candidates
        if lesson["id"] not in completed_all_time
        and lesson["id"] not in completed_today
    ]
    previously_completed = [
        lesson
        for lesson in candidates
        if lesson["id"] in completed_all_time
        and lesson["id"] not in completed_today
    ]
    # Keep today's completed lessons visible when the plan is rebuilt after a
    # lesson. Otherwise they fall behind unfinished lessons and the dashboard
    # appears not to update even though the completion was saved correctly.
    ordered = completed_in_plan + unfinished + previously_completed

    due_count = count_due_words(personal_words, today)
    show_review = due_count > 0 or DICTIONARY_REVIEW_ID in completed_today
    lesson_limit = len(candidates) if time_budget_minutes in DAILY_TIME_MODES else max(1, min(10, daily_task_limit)) - int(show_review)
    plan = [_with_skill(lesson) for lesson in ordered[:lesson_limit]]

    reinforcement = _reinforcement_task(
        candidates,
        recent_completion_results,
        completed_today=completed_today,
        today=today,
    )
    if reinforcement is not None and lesson_limit >= 1:
        plan = [task for task in plan if task["id"] != reinforcement["id"]]
        plan.insert(0 if lesson_limit == 1 else min(1, len(plan)), reinforcement)
        plan = plan[:lesson_limit]
        # Scheduling must not remove today's already completed lessons.
        plan = [_with_skill(lesson) for lesson in completed_in_plan] + [
            item for item in plan if item["id"] not in completed_today
        ]

    if show_review:
        plan.append(
            {
                "id": DICTIONARY_REVIEW_ID,
                "kind": "dictionary-review",
                "title": "Повторение словаря",
                "description": (
                    f"{due_count} {_russian_word_label(due_count)} к повторению"
                    if due_count else "Повторение слов"
                ),
                "minutes": min(10, max(3, due_count)),
                "emoji": "🧠",
                "level": level,
            }
        )

    for task in plan:
        task["completed"] = task["id"] in completed_today
    if time_budget_minutes in DAILY_TIME_MODES:
        plan = _fit_time_budget(plan, time_budget_minutes)
    return plan


def _fit_time_budget(plan: list[dict], budget: int) -> list[dict]:
    """Fit pending work to a budget without hiding today's completed tasks."""
    mandatory = [
        task
        for task in plan
        if task.get("completed") is True or task.get("kind") == "dictionary-review" or task.get("plan_type") == "reinforcement"
    ]
    selected_ids = {task["id"] for task in mandatory}
    total = sum(task_minutes(task) for task in mandatory)
    for task in plan:
        if task["id"] in selected_ids:
            continue
        minutes = task_minutes(task)
        if selected_ids and total + minutes > budget:
            continue
        selected_ids.add(task["id"])
        total += minutes
    return [task for task in plan if task["id"] in selected_ids] or plan[:1]


def task_minutes(task: dict) -> int:
    raw_minutes = task.get("minutes")
    if (
        isinstance(raw_minutes, int)
        and not isinstance(raw_minutes, bool)
        and raw_minutes > 0
    ):
        return raw_minutes
    return 5


def _with_skill(lesson: dict) -> dict:
    task = dict(lesson)
    task["skill"] = lesson_skill(task)
    return task


def _reinforcement_task(
    lessons: list[dict],
    results: tuple[dict, ...],
    *,
    completed_today: frozenset[str],
    today: date,
) -> dict | None:
    lesson_by_id = {lesson["id"]: lesson for lesson in lessons}
    candidates = []
    for result in latest_completions(results, today).values():
        lesson_id = result.get("lesson_id")
        lesson = lesson_by_id.get(lesson_id)
        total, known = result.get("cards_total"), result.get("cards_known")
        try:
            plan_date = date.fromisoformat(result.get("plan_date", ""))
        except (TypeError, ValueError):
            continue
        if (
            lesson is None
            or lesson_id in completed_today
            or not isinstance(total, int)
            or isinstance(total, bool)
            or total <= 0
            or not isinstance(known, int)
            or isinstance(known, bool)
            or not 0 <= known <= total
            or known / total >= 0.7
            or plan_date >= today
            or (today - plan_date).days > 29
        ):
            continue
        candidates.append((known / total, -plan_date.toordinal(), lesson_id, lesson, known, total))
    if not candidates:
        return None
    _, negative_date, _, lesson, known, total = min(candidates)
    plan_date = date.fromordinal(-negative_date)
    task = _with_skill(lesson)
    skill = task["skill"]
    task.update(
        {
            "title": f"Закрепить: {lesson['title']}",
            "description": f"{skill['label']}: результат {known} из {total} — стоит закрепить",
            "plan_type": "reinforcement",
            "reinforcement_reason": {
                "cards_known": known,
                "cards_total": total,
                "threshold_percent": RECHECK_THRESHOLD_PERCENT,
                "due_date": recheck_date({"cards_known": known, "cards_total": total, "plan_date": plan_date.isoformat()}).isoformat(),
                "skill": skill,
            },
        }
    )
    return task


def count_due_words(words: list[dict] | None, today: date) -> int:
    """Count cards the learner can actually open in dictionary practice."""
    return sum(
        1 for word in (words or [])
        if is_reviewable_word(word) and is_review_due(word.get("next_review_date"), today)
    )


def _russian_word_label(count: int) -> str:
    if count % 10 == 1 and count % 100 != 11:
        return "слово"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "слова"
    return "слов"


def daily_plan_progress(plan: list[dict]) -> dict:
    """Weight completion by planned duration, never by measured study time."""
    estimated = sum(task_minutes(task) for task in plan)
    completed = sum(task_minutes(task) for task in plan if task.get("completed") is True)
    return {
        "estimated_minutes": estimated,
        "completed_estimated_minutes": completed,
        "completed_count": sum(task.get("completed") is True for task in plan),
        "progress_percent": round(completed / estimated * 100) if estimated else 0,
    }
