"""Owner-scoped course summaries and adapters for the existing review schedules."""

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


def spanish_progress_summary(rows):
    completed = {key for key, row in rows.items() if row.completed_on is not None}
    return {
        "completed_lesson_count": sum(lesson.id in completed for lesson in LESSONS),
        "completed_reading_count": sum(reading_storage_key(reading.id) in completed for reading in READINGS),
        "completed_drill_count": sum(
            interactive_storage_key(lesson.id, kind) in completed and bool(build(lesson))
            for lesson in LESSONS for kind, _, build in KINDS
        ),
    }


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
