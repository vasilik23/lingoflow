"""Small, optional text roleplays for selected Spanish missions."""

from polskiflow.spanish_lessons import interface_language


def turn(line, *choices):
    return {"line": line, "choices": [{"label": label, "target": target} for label, target in choices]}


def ending(line, reached):
    return {"line": line, "choices": [], "result": "success" if reached else "miss"}


SCENARIOS = {
    "directions": {
        "nodes": {
            "start": turn("Hola, ¿puedo ayudarte?",
                          ("Perdona, ¿dónde está la estación?", "station"),
                          ("Perdona, ¿está lejos?", "vague")),
            "station": turn("¿La estación de tren o la de autobuses?",
                            ("La de autobuses, por favor.", "bus"),
                            ("La de tren, por favor.", "train")),
            "vague": turn("¿Qué lugar buscas?",
                          ("Busco la estación de tren.", "train"),
                          ("Busco el museo.", "museum")),
            "train": ending("Sigue recto y gira a la derecha. La estación está junto al parque.", True),
            "bus": ending("La estación de autobuses está al final de esta calle, a la izquierda.", False),
            "museum": ending("El museo está en la plaza, frente al ayuntamiento.", False),
        },
        "copy": {
            "ru": ("Ты ищешь железнодорожный вокзал. Узнай, как до него дойти.",
                   "Ты получил маршрут до нужного вокзала.",
                   "Собеседник объяснил дорогу в другое место. Попробуй уточнить: la estación de tren."),
            "pl": ("Szukasz dworca kolejowego. Dowiedz się, jak tam dojść.",
                   "Wiesz już, jak dojść na właściwy dworzec.",
                   "Rozmówca podał drogę w inne miejsce. Spróbuj doprecyzować: la estación de tren."),
            "en": ("You're looking for the train station. Find out how to walk there.",
                   "You got directions to the station you wanted.",
                   "You got directions somewhere else. Try specifying la estación de tren."),
        },
    },
    "a2-order-mixup": {
        "nodes": {
            "start": turn("¿Está todo bien?",
                          ("Sí, gracias.", "bill"),
                          ("Perdone, pedí una sopa y me trajeron una ensalada.", "change")),
            "change": turn("Lo siento. ¿Quiere que se la cambie?",
                           ("Sí, por favor. Quería la sopa.", "soup"),
                           ("No, gracias. Me quedo con la ensalada.", "salad")),
            "bill": turn("Perfecto. ¿Le traigo la cuenta?",
                         ("Sí, la cuenta, por favor.", "pay"),
                         ("Un momento. Pedí una sopa, no una ensalada. ¿Puede cambiarla?", "soup")),
            "soup": ending("Claro. Ahora le traigo la sopa.", True),
            "salad": ending("De acuerdo. Le dejo la ensalada.", False),
            "pay": ending("Claro. Ahora le traigo la cuenta.", False),
        },
        "copy": {
            "ru": ("Ты заказал суп, но принесли салат. Попроси заменить блюдо.",
                   "Официант понял, что случилось, и принесёт суп.",
                   "Заказ остался прежним. Можно объяснить ошибку и попросить заменить блюдо."),
            "pl": ("Zamawiasz zupę, ale dostajesz sałatkę. Poproś o wymianę dania.",
                   "Kelner rozumie, co się stało, i przyniesie zupę.",
                   "Zamówienie się nie zmieniło. Możesz wyjaśnić pomyłkę i poprosić o wymianę."),
            "en": ("You ordered soup but got a salad. Ask the server to replace it.",
                   "The server understood what happened and will bring the soup.",
                   "The order hasn't changed. Try explaining the mix-up and asking for the soup."),
        },
    },
}
UI = {
    "ru": {"title": "Разыграй диалог", "reply": "Что ответишь?", "you": "Ты", "partner": "Собеседник",
           "restart": "Попробовать иначе", "skip": "Перейти к письму"},
    "pl": {"title": "Odegraj dialog", "reply": "Co odpowiesz?", "you": "Ty", "partner": "Rozmówca",
           "restart": "Spróbuj inaczej", "skip": "Przejdź do pisania"},
    "en": {"title": "Role-play the dialogue", "reply": "What will you say?", "you": "You", "partner": "Partner",
           "restart": "Try a different reply", "skip": "Go to writing"},
}


def roleplay_context(lesson_id):
    scenario = SCENARIOS.get(lesson_id)
    if not scenario:
        return None
    language = interface_language()
    goal, success, miss = scenario["copy"].get(language, scenario["copy"]["ru"])
    return {
        **UI.get(language, UI["ru"]),
        "goal": goal,
        "flow": {"nodes": scenario["nodes"], "results": {"success": success, "miss": miss}},
    }
