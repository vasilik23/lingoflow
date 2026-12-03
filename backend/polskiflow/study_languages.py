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
    intro_level: str | None = None
    review_query: str | None = None


# Add only languages that have a working learner-facing destination.
STUDY_LANGUAGES = (
    StudyLanguage("pl", "course", {
        "ru": ("Польский", "Курс A1–C2 · Темы и уроки"),
        "pl": ("Polski", "Kurs A1–C2 · Tematy i lekcje"),
        "en": ("Polish", "A1–C2 course · Topics and lessons"),
    }),
    StudyLanguage("es", "spanish-cafe-pilot", {
        "ru": ("Испанский", "A1 · Пробный урок: заказать в кафе"),
        "pl": ("Hiszpański", "A1 · Lekcja próbna: zamawianie w kawiarni"),
        "en": ("Spanish", "A1 · Sample lesson: ordering at a café"),
    }, availability_flag="SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS",
       intro_level="A1", review_query="phase=review"),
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
            "intro_level": entry.intro_level, "review_query": entry.review_query,
        })
    return {"title": title, "description": description, "courses": courses}
