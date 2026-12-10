"""Pure progress rules, independent from HTTP, Django, and PostgreSQL."""

from datetime import date, timedelta
from typing import Optional


def next_streak(current: int, last_active_date: Optional[date], today: date) -> int:
    """Calculate the streak after completing a lesson on ``today``."""

    if current < 0:
        raise ValueError("current streak cannot be negative")

    if last_active_date == today:
        return current

    if last_active_date == today - timedelta(days=1):
        return current + 1

    return 1


def current_streak(active_dates: list[date], today: date) -> int:
    """Return the consecutive-day streak visible on ``today``.

    A streak remains visible until the end of the day after the latest activity,
    giving the learner the current day to continue it.
    """

    dates = sorted(set(active_dates), reverse=True)
    if not dates or dates[0] not in {today, today - timedelta(days=1)}:
        return 0

    streak = 1
    expected = dates[0] - timedelta(days=1)
    for active_date in dates[1:]:
        if active_date != expected:
            break
        streak += 1
        expected -= timedelta(days=1)
    return streak


def streak_with_weekly_freeze(active_dates: list[date], today: date) -> tuple[int, bool]:
    """Count active days and bridge single gaps at most once in any seven days."""
    day = timedelta(days=1)
    dates = sorted({active for active in active_dates if active <= today})
    if not dates or today - dates[-1] > 2 * day:
        return 0, False

    count = 1
    assisted = False
    last_freeze = None
    for previous, active in zip(dates, dates[1:]):
        if active - previous == day:
            count += 1
            continue
        missed = previous + day
        if active - previous == 2 * day and (
            last_freeze is None or missed - last_freeze >= 7 * day
        ):
            last_freeze = missed
            assisted = True
            count += 1
        else:
            count, assisted = 1, False

    if today - dates[-1] == 2 * day:
        missed = today - day
        if last_freeze is not None and missed - last_freeze < 7 * day:
            return 0, False
        assisted = True
    return count, assisted
