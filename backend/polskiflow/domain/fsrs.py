"""Day-granularity FSRS-4.5 using the existing dictionary review columns.

Zero database migrations required:
- ``ease_factor`` (1.3..3.0) stores inverted FSRS difficulty ``D`` (10.0..1.0).
- ``interval_days`` stores memory stability ``S`` in days (1..365).
- ``repetitions`` still tracks consecutive successful recalls.

Existing SM-2 rows retain their due dates. Their interval and ease seed the
memory state on the first new review. Fractional stability is rounded to days.
"""

from __future__ import annotations

from datetime import date, timedelta
from math import exp, expm1, floor

from django.conf import settings

from polskiflow.domain.sm2 import MIN_EASE_FACTOR, ReviewQuality, Sm2Result, Sm2State, sm2_next

MAX_EASE_FACTOR = 3.0
MAX_INTERVAL_DAYS = 365
FORGETTING_FACTOR = 19 / 81  # At 90% target retention, interval equals stability.

# Standard FSRS-4.5 weights (w0..w16)
_W = (
    0.4872, 1.4003, 3.7145, 13.8206,
    5.1618, 1.2298, 0.8975, 0.031,
    1.6474, 0.1367, 1.0461, 2.1072,
    0.0793, 0.3246, 1.587, 0.2272, 2.8755,
)

_GRADE: dict[ReviewQuality, int] = {
    "again": 1,
    "hard": 2,
    "good": 3,
    "easy": 4,
    "know": 4,
}


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _ease_to_difficulty(ease_factor: float) -> float:
    span = MAX_EASE_FACTOR - MIN_EASE_FACTOR
    ratio = _clamp((ease_factor - MIN_EASE_FACTOR) / span, 0.0, 1.0)
    return _clamp(10.0 - ratio * 9.0, 1.0, 10.0)


def _difficulty_to_ease(difficulty: float) -> float:
    span = MAX_EASE_FACTOR - MIN_EASE_FACTOR
    ratio = _clamp((10.0 - difficulty) / 9.0, 0.0, 1.0)
    return round(_clamp(MIN_EASE_FACTOR + ratio * span, MIN_EASE_FACTOR, MAX_EASE_FACTOR), 4)


def fsrs_next(
    state: Sm2State, quality: ReviewQuality, today: date, *, last_review: date | None = None,
) -> Sm2Result:
    if quality not in _GRADE:
        raise ValueError("unknown review quality")

    grade = _GRADE[quality]
    if state.interval_days <= 0:
        stability = _W[grade - 1]
        difficulty = _clamp(_W[4] - (grade - 3) * _W[5], 1.0, 10.0)
    else:
        stability = float(state.interval_days)
        difficulty = _ease_to_difficulty(state.ease_factor)
        elapsed = max(0, (today - last_review).days) if last_review else state.interval_days
        forgotten = 1 - (1 + FORGETTING_FACTOR * elapsed / stability) ** -0.5
        if grade == 1:
            stability = min(stability, _W[11] * difficulty ** -_W[12]
                            * ((stability + 1) ** _W[13] - 1) * exp(_W[14] * forgotten))
        else:
            hard_penalty = _W[15] if grade == 2 else 1.0
            easy_bonus = _W[16] if grade == 4 else 1.0
            stability *= 1 + (
                exp(_W[8]) * (11 - difficulty) * stability ** -_W[9]
                * expm1(_W[10] * forgotten) * hard_penalty * easy_bonus
            )
        difficulty = _clamp(
            _W[7] * _W[4] + (1 - _W[7]) * (difficulty - _W[6] * (grade - 3)),
            1.0, 10.0,
        )

    interval = max(1, min(MAX_INTERVAL_DAYS, floor(stability + 0.5)))
    return Sm2Result(
        ease_factor=_difficulty_to_ease(difficulty),
        interval_days=interval,
        repetitions=state.repetitions + 1 if grade > 1 else 0,
        next_review_date=today + timedelta(days=interval),
    )


def schedule_next(
    state: Sm2State, quality: ReviewQuality, today: date, *, last_review: date | None = None,
) -> Sm2Result:
    if settings.FSRS_SCHEDULER_ENABLED:
        return fsrs_next(state, quality, today, last_review=last_review)
    return sm2_next(state, quality, today)
