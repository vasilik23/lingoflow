"""Optional phrase reconstruction before free writing in selected Spanish lessons."""

from django.urls import reverse

from polskiflow.spanish_lessons import interface_language

# Parts are authored in spoken order; the second tuple gives their display order.
EXERCISES = {
    "time-transport": (("Un billete", "de ida,", "por favor."), (1, 2, 0)),
    "cafe": (("Un café", "con", "leche,", "por favor."), (2, 0, 3, 1)),
    "a1-pharmacy": (("Necesito", "algo para", "el dolor", "de cabeza."), (2, 0, 3, 1)),
    "a1-numbers-prices": (("¿Puedo", "pagar", "con", "tarjeta?"), (2, 0, 3, 1)),
    "a2-exchange-size": (("¿Puedo", "cambiarlos", "por", "una talla", "más?"), (3, 1, 4, 0, 2)),
    "a2-train-cancelled": (("¿Puedo", "usar", "el mismo", "billete?"), (2, 3, 1, 0)),
    "a2-apartment-repair": (("No funciona", "la calefacción", "en el", "salón."), (2, 0, 3, 1)),
    "b1-service-complaint": (("Todavía", "no ha llegado", "a mi", "domicilio."), (2, 3, 0, 1)),
    "b1-project-deadline": (("Necesito que", "revises", "el informe", "antes del jueves."), (2, 0, 3, 1)),
    "b2-policy-proposal": (("Es imprescindible", "que reduzcamos", "los trámites", "internos."), (2, 0, 3, 1)),
    "b2-customer-escalation": (("Nos comprometemos", "a aplicar", "un descuento", "en la factura."), (2, 0, 3, 1)),
    "b1-doctor-specialist": (("La doctora", "me recomendó", "que descansara", "unos días."), (2, 0, 3, 1)),
    "b1-volunteer-community": (("Llevamos tres meses", "organizando", "talleres gratuitos", "en el barrio."), (2, 0, 3, 1)),
    "b2-urban-mobility": (("Apoyaremos", "el plan", "con tal de que", "se refuerce el autobús."), (2, 0, 3, 1)),
    "b2-career-feedback": (("De haberlo", "sabido antes,", "habría presentado", "mi candidatura."), (2, 0, 3, 1)),
}
COPY = {
    "ru": {
        "title": "Собери фразу",
        "instructions": "Нажимай на части по порядку. Чтобы убрать часть, нажми на неё в своей фразе.",
        "selected": "Твоя фраза", "choices": "Части фразы",
        "check": "Проверить фразу", "reset": "Начать заново", "skip": "Перейти к письму",
        "correct": "Верно! Теперь попробуй написать свой ответ.",
        "standalone_correct": "Верно, фраза собрана!",
        "wrong": "Порядок пока не тот. Начни с «{first}».",
    },
    "pl": {
        "title": "Ułóż zdanie",
        "instructions": "Wybieraj fragmenty po kolei. Aby usunąć fragment, wybierz go w swoim zdaniu.",
        "selected": "Twoje zdanie", "choices": "Fragmenty zdania",
        "check": "Sprawdź zdanie", "reset": "Zacznij od nowa", "skip": "Przejdź do pisania",
        "correct": "Dobrze! Teraz spróbuj napisać własną odpowiedź.",
        "standalone_correct": "Dobrze, zdanie jest poprawne!",
        "wrong": "To jeszcze nie ta kolejność. Zacznij od „{first}”.",
    },
    "en": {
        "title": "Build the sentence",
        "instructions": "Choose the parts in order. To remove a part, select it in your sentence.",
        "selected": "Your sentence", "choices": "Sentence parts",
        "check": "Check the sentence", "reset": "Start over", "skip": "Go to writing",
        "correct": "That's right! Now try writing your own reply.",
        "standalone_correct": "That's right! You built the sentence.",
        "wrong": "Not quite. Try starting with “{first}”.",
    },
}


def phrase_builder_context(lesson_id, *, standalone=False):
    exercise = EXERCISES.get(lesson_id)
    if not exercise:
        return None
    parts, order = exercise
    labels = COPY.get(interface_language(), COPY["ru"])
    return {
        **labels,
        "correct": labels["standalone_correct"] if standalone else labels["correct"],
        "parts": [(index, parts[index]) for index in order],
        "wrong": labels["wrong"].format(first=parts[0]),
        "complete_url": reverse("spanish-interactive-complete", kwargs={"lesson_id": lesson_id, "kind": "phrase_builder"}),
    }
