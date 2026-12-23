"""Web catalogue of available study languages, independent of interface locale."""

from dataclasses import dataclass

from django.conf import settings
from django.utils.translation import get_language


@dataclass(frozen=True)
class StudyLanguage:
    code: str
    route: str
    labels: dict[str, tuple[str, str]]
    availability_flag: str | None = None
    review_query: str | None = None
    level_range: str | None = None


# Add only languages that have a working learner-facing destination.
STUDY_LANGUAGES = (
    StudyLanguage("pl", "course", {
        "ru": ("Польский", "Курс A1–C2 · Темы и уроки"),
        "pl": ("Polski", "Kurs A1–C2 · Tematy i lekcje"),
        "en": ("Polish", "A1–C2 course · Topics and lessons"),
    }),
    StudyLanguage("es", "spanish-cafe-pilot", {
        "ru": ("Испанский", "Короткие уроки по ситуациям и повторение фраз"),
        "pl": ("Hiszpański", "Krótkie lekcje sytuacyjne i powtórki zwrotów"),
        "en": ("Spanish", "Short scenario-based lessons and phrase reviews"),
    }, availability_flag="SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS",
       review_query="phase=review", level_range="A1–B2"),
    StudyLanguage("en", "learn-hub", {
        "ru": ("Английский", "Уроки A1–B2, аудирование, фразы и диалоги"),
        "pl": ("Angielski", "Lekcje A1–B2, słuchanie, zwroty i dialogi"),
        "en": ("English", "A1–B2 lessons, listening, phrases, and dialogues"),
    }, availability_flag="ENGLISH_COURSE_ENABLED", level_range="A1–B2"),
)

PAGE_COPY = {
    "ru": ("Языки", "Выбери язык, который хочешь учить."),
    "pl": ("Języki", "Wybierz język, którego chcesz się uczyć."),
    "en": ("Languages", "Choose the language you want to study."),
}


def study_languages_context():
    language = (get_language() or "ru").split("-", 1)[0]
    title, description = PAGE_COPY.get(language, PAGE_COPY["ru"])
    courses = []
    for entry in STUDY_LANGUAGES:
        if entry.availability_flag and not getattr(settings, entry.availability_flag, False):
            continue
        name, summary = entry.labels.get(language, entry.labels["ru"])
        courses.append({
            "code": entry.code, "route": entry.route, "name": name, "summary": summary,
            "level_range": entry.level_range, "review_query": entry.review_query,
        })
    from polskiflow.package_courses import available_packages

    courses.extend({
        "code": course.id, "route": "learn-hub", "name": course.localized_title,
        "summary": course.level, "level_range": course.level, "review_query": None,
    } for course in available_packages().values())
    return {"title": title, "description": description, "courses": courses}
