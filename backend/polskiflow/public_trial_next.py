"""Honest first-week suggestions after guest trials; no account state is carried over."""

_COPY = {
    "ru": {
        "title": "С чего начать на первой неделе",
        "privacy": "Ответ из демо не попадёт в прогресс.",
        "es": "Попробуй три коротких урока: заказ в кафе, знакомство и вопрос, как пройти.",
        "en": "Попробуй три коротких урока: заказ в кофейне, уточнение дороги и заселение в отель.",
        "A1": "Начни с трёх коротких занятий: представься, ответь на простой вопрос и повтори слова на слух.",
        "A2": "Потренируй бытовую ситуацию, прочитай короткий текст и повтори новые слова на слух.",
        "B1": "Потренируйся объяснять причину, проверь себя на коротком тексте и напиши связный ответ.",
    },
    "pl": {
        "title": "Od czego zacząć w pierwszym tygodniu",
        "privacy": "Odpowiedź z demo nie zapisze się w postępach.",
        "es": "Wypróbuj trzy krótkie lekcje: zamówienie w kawiarni, przedstawianie się i pytanie o drogę.",
        "en": "Wypróbuj trzy krótkie lekcje: zamówienie w kawiarni, pytanie o drogę i zameldowanie w hotelu.",
        "A1": "Zacznij od trzech krótkich ćwiczeń: przedstaw się, odpowiedz na proste pytanie i powtórz słowa ze słuchu.",
        "A2": "Przećwicz codzienną sytuację, przeczytaj krótki tekst i powtórz nowe słowa ze słuchu.",
        "B1": "Poćwicz wyjaśnianie przyczyny, sprawdź rozumienie krótkiego tekstu i napisz spójną odpowiedź.",
    },
    "en": {
        "title": "Where to start in your first week",
        "privacy": "Your demo answer won’t count toward your progress.",
        "es": "Try three short lessons: ordering in a café, introducing yourself, and asking for directions.",
        "en": "Try three short lessons: ordering in a café, asking for directions, and checking into a hotel.",
        "A1": "Start with three short activities: introduce yourself, answer a simple question, and review words by listening.",
        "A2": "Practise an everyday situation, read a short text, and review new words by listening.",
        "B1": "Practise explaining why, check your understanding of a short text, and write a connected response.",
    },
}


def trial_next(locale, route):
    copy = _COPY.get(locale, _COPY["ru"])
    return {"title": copy["title"], "privacy": copy["privacy"], "suggestion": copy.get(route, copy["A1"])}
