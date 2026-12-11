"""Owner-scoped course summaries and adapters for the existing review schedules."""

from datetime import timedelta

from polskiflow.domain.progress import streak_with_weekly_freeze
from polskiflow.spanish_interactive import KINDS, interactive_storage_key
from polskiflow.spanish_lessons import LESSONS, interface_language
from polskiflow.spanish_pilot import vocab_storage_key
from polskiflow.spanish_reading import READINGS, reading_storage_key
from polskiflow.spanish_reading_vocab import reading_vocab_key


def spanish_review_catalog(*, localized=False):
    """Allow only existing lesson and vocabulary keys, never arbitrary saved rows."""
    cards = {}
    locale = interface_language()
    column = {"pl": 2, "en": 3}.get(locale, 1)
    for lesson in LESSONS:
        if localized:
            copy = lesson.localized()
            cards[lesson.id] = (copy["recall"], lesson.phrase, copy["title"])
            for index, (phrase, meaning) in enumerate(copy["vocab"]):
                cards[vocab_storage_key(lesson.id, index)] = (meaning, phrase, copy["title"])
        else:
            cards[lesson.id] = None
            cards.update({vocab_storage_key(lesson.id, index): None for index in range(len(lesson.vocab.get("ru", ())))})
    for reading in READINGS:
        for index, entry in enumerate(reading.glossary):
            cards[reading_vocab_key(reading.id, index)] = (
                entry[column], entry[0], reading.titles.get(locale, reading.title_es),
            ) if localized else None
    return cards


def spanish_due_keys(rows, today, allowed=None):
    if allowed is None:
        allowed = spanish_review_catalog()
    return sorted(
        (key for key, row in rows.items() if key in allowed and row.due_on and row.due_on <= today),
        key=lambda key: (rows[key].due_on, key),
    )


def spanish_completed_activities(rows):
    """Use the same known activity IDs for progress totals and history."""
    done = {key for key, row in rows.items() if row.completed_on is not None}
    for lesson in LESSONS:
        if lesson.id in done:
            yield lesson.id, "lesson", lesson
        for kind, _, build in KINDS:
            key = interactive_storage_key(lesson.id, kind)
            if key in done and build(lesson):
                yield key, kind, lesson
    for reading in READINGS:
        key = reading_storage_key(reading.id)
        if key in done:
            yield key, "reading", reading


def spanish_history_page(rows, today, *, days, page, page_size):
    """Keep the same completion IDs, dates and ordering on web and Expo."""
    start = today - timedelta(days=days - 1) if days is not None else None
    entries = [
        (key, kind, content, rows[key].completed_on)
        for key, kind, content in spanish_completed_activities(rows)
        if rows[key].completed_on <= today and (start is None or rows[key].completed_on >= start)
    ]
    entries.sort(key=lambda item: (-item[3].toordinal(), item[0]))
    offset = (page - 1) * page_size
    return entries[offset:offset + page_size], len(entries) > offset + page_size


def spanish_streak(rows, today, *, browser_lessons=None, browser_vocabulary=None, browser_completions=()):
    """Recognize catalogue completions and actual reviews, never saves or drafts."""
    days = {rows[key].completed_on for key, _, _ in spanish_completed_activities(rows)}
    cards = spanish_review_catalog()
    days.update(row.last_reviewed_on for key, row in rows.items() if key in cards)
    for row in (browser_lessons or {}).values():
        days.update((row.completed_on, row.last_reviewed_on))
    days.update(row.last_reviewed_on for row in (browser_vocabulary or {}).values())
    for completed in browser_completions:
        days.update(completed.values())
    days.discard(None)
    streak_days, freeze_used = streak_with_weekly_freeze(list(days), today)
    return {"streak_days": streak_days, "streak_freeze_used": freeze_used}


def spanish_progress_summary(rows):
    counts = {"completed_lesson_count": 0, "completed_reading_count": 0, "completed_drill_count": 0}
    for _, kind, _ in spanish_completed_activities(rows):
        if kind in {"lesson", "reading"}:
            counts[f"completed_{kind}_count"] += 1
        else:
            counts["completed_drill_count"] += 1
    return counts


def spanish_review_snapshot(rows, today):
    catalog = spanish_review_catalog(localized=True)
    cards = []
    for key in spanish_due_keys(rows, today, catalog):
        row = rows[key]
        prompt, answer, context = catalog[key]
        cards.append({
            "id": key, "prompt": prompt, "answer": answer, "context": context,
            "due_on": row.due_on.isoformat(),
            "reviewed_on": row.last_reviewed_on.isoformat() if row.last_reviewed_on else None,
        })
    return cards
