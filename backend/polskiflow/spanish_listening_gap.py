"""Optional audio gap exercises based on existing Spanish phrase recordings."""

from django.urls import reverse

from polskiflow.spanish_lessons import interface_language

EXERCISES = {
    "a2-yesterday": (("caja", "bolsa", "mochila"), 1),
    "introductions": (("Eva", "Ana", "Lola"), 1),
    "a1-family": (("hermana", "prima", "amiga"), 0),
    "a1-weather-plans": (("lluvia", "sol", "viento"), 1),
    "a2-weekend-plans": (("parque", "teatro", "cine"), 2),
    "a2-hotel-luggage": (("equipaje", "dinero", "abrigo"), 0),
    "a2-restaurant-allergy": (("mariscos", "frutos", "lácteos"), 1),
    "b1-remote-work-debate": (("presencial", "híbrido", "nocturno"), 1),
    "b1-travel-insurance": (("factura", "denuncia", "maleta"), 1),
    "b2-media-factcheck": (("copias", "fuentes", "pruebas"), 1),
    "b2-sustainability-report": (("locales", "regionales", "centrales"), 1),
    "b1-bank-mortgage": (("hipoteca", "factura", "nómina"), 0),
    "b1-car-rental": (("golpe", "vuelo", "cambio"), 0),
    "b2-ai-ethics": (("auditar", "ocultar", "duplicar"), 0),
    "b2-consumer-rights": (("crédito", "reembolso", "descuento"), 1),
}
COPY = {
    "ru": {
        "title": "Услышь пропущенное слово",
        "instructions": "Послушай фразу и выбери слово, которое услышишь.",
        "blank": "пропуск", "options": "Какое слово прозвучало?",
        "check": "Проверить слово", "transcript": "Показать текст записи",
        "skip": "Перейти к письму", "correct": "Верно! Слово вставлено в фразу.",
        "wrong": "Не совсем. Послушай ещё раз, можно в медленном темпе.",
    },
    "pl": {
        "title": "Usłysz brakujące słowo",
        "instructions": "Posłuchaj zdania i wybierz słowo, które usłyszysz.",
        "blank": "luka", "options": "Które słowo słyszysz?",
        "check": "Sprawdź słowo", "transcript": "Pokaż tekst nagrania",
        "skip": "Przejdź do pisania", "correct": "Dobrze! Słowo uzupełniło zdanie.",
        "wrong": "Nie tym razem. Posłuchaj jeszcze raz, w razie potrzeby wolniej.",
    },
    "en": {
        "title": "Listen for the missing word",
        "instructions": "Listen to the sentence and choose the word you hear.",
        "blank": "blank", "options": "Which word did you hear?",
        "check": "Check the word", "transcript": "Show the recording transcript",
        "skip": "Go to writing", "correct": "That's right! You filled in the missing word.",
        "wrong": "Not quite. Listen again, at the slower speed if it helps.",
    },
}


def listening_gap_context(lesson):
    exercise = EXERCISES.get(lesson.id)
    if not exercise:
        return None
    options, correct = exercise
    before, word, after = lesson.phrase.partition(options[correct])
    if not word or word in after:
        return None
    language = interface_language()
    return {
        **COPY.get(language, COPY["ru"]),
        "lang": language if language in COPY else "ru",
        "choices": options,
        "answer_index": correct,
        "before": before,
        "after": after,
        "complete_url": reverse("spanish-interactive-complete", kwargs={"lesson_id": lesson.id, "kind": "listening_gap"}),
    }
