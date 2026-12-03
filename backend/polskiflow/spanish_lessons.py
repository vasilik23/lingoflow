"""Small, ordered Spanish A1 missions; text follows the interface locale."""

from dataclasses import dataclass

from django.utils.translation import get_language


@dataclass(frozen=True)
class Mission:
    id: str
    route: str
    dialogue_es: tuple[str, str]
    choice_groups: tuple[tuple[str, str], tuple[str, str]]
    answer: str
    phrase: str
    copy: dict[str, tuple[str, ...]]

    def localized(self):
        keys = (
            "title", "summary", "dialogue_guide", "start_question", "retry_question",
            "retry_hint", "retry_again", "write_prompt", "write_check", "result", "recall",
        )
        return dict(zip(keys, self.copy.get(interface_language(), self.copy["ru"]), strict=True))


def interface_language():
    return (get_language() or "ru").split("-", 1)[0]


CAFE = Mission(
    "cafe", "spanish-cafe-pilot",
    ("Hola, ¿qué te pongo?", "Un café con leche, por favor."),
    (("Un café con leche, por favor.", "Un café solo, por favor."),
     ("Un té solo, por favor.", "Un té con limón, por favor.")),
    "Un té y un vaso de agua, por favor.", "Un café con leche, por favor.",
    {
        "ru": ("Заказать в кафе", "Закажи напиток и попроси стакан воды.",
               "Привет! Что тебе подать?", "Как заказать кофе с молоком?", "Как заказать чай с лимоном?",
               "Café solo здесь означает чёрный кофе, без молока. Con значит «с»: con leche — с молоком, con limón — с лимоном.",
               "Подсказка: лимон нужно добавить, а не убрать.", "Попроси чай и стакан воды.",
               "Проверь, что попросил и чай, и воду.", "Теперь ты можешь сделать простой заказ.",
               "Как попросить кофе с молоком?"),
        "pl": ("Zamówienie w kawiarni", "Zamów coś do picia i poproś o szklankę wody.",
               "Cześć! Co podać?", "Jak zamówić kawę z mlekiem?", "Jak zamówić herbatę z cytryną?",
               "Café solo oznacza tu czarną kawę bez mleka. Con znaczy „z”: con leche to z mlekiem, a con limón to z cytryną.",
               "Podpowiedź: wybierz herbatę z cytryną, nie samą herbatę.", "Poproś o herbatę i szklankę wody.",
               "Sprawdź, czy prosisz zarówno o herbatę, jak i o wodę.", "Teraz potrafisz złożyć proste zamówienie.",
               "Jak poprosić o kawę z mlekiem?"),
        "en": ("Ordering at a café", "Order a drink and ask for a glass of water.",
               "Hi! What can I get you?", "How do you order coffee with milk?", "How do you order tea with lemon?",
               "Café solo means black coffee without milk. Con means “with”: con leche means with milk, and con limón means with lemon.",
               "Hint: choose the tea with lemon, not the plain tea.", "Ask for tea and a glass of water.",
               "Check that you asked for both tea and water.", "You can now place a simple order.",
               "How do you ask for coffee with milk?"),
    },
)
INTRODUCTIONS = Mission(
    "introductions", "spanish-introductions-pilot",
    ("Hola, me llamo Ana. ¿Cómo te llamas?", "Me llamo Pablo. Mucho gusto."),
    (("Me llamo Pablo.", "¿Cómo te llamas?"), ("¿Cómo te llamas?", "Mucho gusto.")),
    "Hola, me llamo Marta. Mucho gusto.", "Hola, me llamo Ana.",
    {
        "ru": ("Познакомиться", "Назови своё имя и вежливо поприветствуй собеседника.",
               "Привет, меня зовут Ана. А как тебя зовут?", "Как сказать «Меня зовут Пабло»?",
               "Как сказать «Приятно познакомиться»?",
               "Me llamo значит «меня зовут», а ¿Cómo te llamas? — «как тебя зовут?».",
               "Подсказка: сейчас не нужно спрашивать имя собеседника.", "Поприветствуй собеседника, представься как Марта и скажи, что рада знакомству.",
               "Проверь, что поздоровался, назвал имя и сказал «приятно познакомиться».", "Теперь ты можешь представиться по-испански.",
               "Как сказать «Привет, меня зовут Ана»?"),
        "pl": ("Poznawanie się", "Podaj swoje imię i uprzejmie przywitaj rozmówcę.",
               "Cześć, mam na imię Ana. A ty jak masz na imię?", "Jak powiedzieć „Mam na imię Pablo”?",
               "Jak powiedzieć „Miło cię poznać”?",
               "Me llamo znaczy „mam na imię”, a ¿Cómo te llamas? to pytanie „jak masz na imię?”.",
               "Podpowiedź: tym razem nie pytasz o imię.", "Przywitaj się, przedstaw jako Marta i powiedz „miło cię poznać”.",
               "Sprawdź, czy jest powitanie, imię i uprzejme zakończenie.", "Teraz potrafisz się przedstawić po hiszpańsku.",
               "Jak powiedzieć „Cześć, mam na imię Ana”?"),
        "en": ("Introducing yourself", "Say your name and greet someone politely.",
               "Hi, my name is Ana. What's your name?", "How do you say “My name is Pablo”?",
               "How do you say “Nice to meet you”?",
               "Me llamo means “my name is”, and ¿Cómo te llamas? means “what’s your name?”.",
               "Hint: you aren't asking for the other person's name this time.", "Say hello, introduce yourself as Marta, and say “nice to meet you”.",
               "Check for a greeting, your name and a polite line.", "You can now introduce yourself in Spanish.",
               "How do you say “Hi, my name is Ana”?"),
    },
)
DIRECTIONS = Mission(
    "directions", "spanish-directions-pilot",
    ("Perdona, ¿dónde está la estación?", "Sigue recto y gira a la derecha."),
    (("¿Dónde está la estación?", "¿Dónde está el museo?"), ("Gira a la izquierda.", "Gira a la derecha.")),
    "Perdona, ¿dónde está el museo?", "Perdona, ¿dónde está la estación?",
    {
        "ru": ("Спросить дорогу", "Найди вокзал и пойми короткую подсказку о дороге.",
               "Извини, где вокзал?", "Как спросить, где вокзал?", "Как сказать «Поверни направо»?",
               "La estación — вокзал, а el museo — музей. Для вопроса «где находится?» используй ¿Dónde está…?",
               "Подсказка: derecha — направо, izquierda — налево.", "Извинись и спроси, где музей.",
               "Проверь вежливое начало и название места.", "Теперь ты можешь спросить дорогу.",
               "Как сказать «Извини, где вокзал»?"),
        "pl": ("Pytanie o drogę", "Zapytaj o dworzec i zrozum krótką wskazówkę.",
               "Przepraszam, gdzie jest dworzec?", "Jak zapytać, gdzie jest dworzec?", "Jak powiedzieć „Skręć w prawo”?",
               "La estación to dworzec, a el museo to muzeum. Aby zapytać, gdzie coś jest, użyj ¿Dónde está…?",
               "Podpowiedź: derecha to w prawo, a izquierda to w lewo.", "Zacznij od „przepraszam” i zapytaj, gdzie jest muzeum.",
               "Sprawdź uprzejmy początek i nazwę miejsca.", "Teraz potrafisz zapytać o drogę.",
               "Jak powiedzieć „Przepraszam, gdzie jest dworzec”?"),
        "en": ("Asking for directions", "Ask where the station is and understand a short direction.",
               "Excuse me, where is the station?", "How do you ask where the station is?", "How do you say “Turn right”?",
               "La estación is the station, while el museo is the museum. Use ¿Dónde está…? to ask where something is.",
               "Hint: derecha is right, and izquierda is left.", "Say “excuse me” and ask where the museum is.",
               "Check that you started politely and asked for the right place.", "You can now ask for directions.",
               "How do you say “Excuse me, where is the station”?"),
    },
)

LESSONS = tuple((CAFE, INTRODUCTIONS, DIRECTIONS))
BY_ID = {lesson.id: lesson for lesson in LESSONS}

UI = {
    "ru": {
        "back": "К урокам", "continue_lesson": "Продолжить урок", "step_choice": "Шаг 1 из 3 · Выбери ответ", "step_write": "Шаг 2 из 3 · Напиши свой ответ",
        "step_done": "Шаг 3 из 3 · Итог", "finish": "Закончить урок", "save_phrase": "Сохранить эту фразу",
        "save_intro": "Это отдельная фраза из урока. Она не заменяет твой ответ.",
        "privacy": "Самопроверка: ответ не отправляется и не оценивается автоматически. Черновик хранится только до закрытия вкладки.",
        "review_title": "Испанское повторение", "review_due": "Пора повторить фразу", "empty": "Пока нет сохранённой фразы.",
        "saved_date": "Фраза сохранена для повторения:", "show_answer": "Показать ответ", "reviewed": "Повторил", "again": "Пройти ещё раз",
        "compare": "Сравнить с примером", "check": "Проверить ответ", "correct": "Верно. Теперь составь свою фразу.",
        "audio": "Прослушать диалог", "audio_slow": "Медленнее", "audio_label": "Синтез речи устройства.",
        "audio_unavailable": "Испанский голос недоступен. Диалог можно прочитать выше.",
        "guest": "Попробуй первый шаг без регистрации.", "guest_done": "Верно! После входа можно продолжить урок.",
        "guest_wrong": "Почти! Обрати внимание на con leche — «с молоком» и попробуй ещё раз.",
        "register": "Создать аккаунт и продолжить", "login": "Войти", "lesson_title": "Испанский A1",
        "placeholder": "Напиши по-испански", "sync_error": "Не удалось сохранить. Попробуй ещё раз.",
        "local_only": "Пока хранится в этом браузере.", "retry": "Попробуй ещё раз",
    },
    "pl": {
        "back": "Do lekcji", "continue_lesson": "Kontynuuj lekcję", "step_choice": "Krok 1 z 3 · Wybierz odpowiedź", "step_write": "Krok 2 z 3 · Napisz własną odpowiedź",
        "step_done": "Krok 3 z 3 · Podsumowanie", "finish": "Zakończ lekcję", "save_phrase": "Zapisz ten zwrot",
        "save_intro": "To osobny zwrot z lekcji. Nie zastępuje twojej odpowiedzi.",
        "privacy": "Samodzielna ocena: tekst nie jest wysyłany ani oceniany automatycznie. Szkic znika po zamknięciu karty.",
        "review_title": "Powtórka hiszpańskiego", "review_due": "Czas powtórzyć zwrot", "empty": "Nie masz jeszcze zapisanego zwrotu.",
        "saved_date": "Zwrot jest zapisany do powtórki:", "show_answer": "Pokaż odpowiedź", "reviewed": "Oznacz jako powtórzone", "again": "Przejdź ponownie",
        "compare": "Porównaj z przykładem", "check": "Sprawdź odpowiedź", "correct": "Dobrze. Teraz ułóż własne zdanie.",
        "audio": "Odtwórz dialog", "audio_slow": "Wolniej", "audio_label": "Synteza mowy urządzenia.",
        "audio_unavailable": "Hiszpański głos jest niedostępny. Dialog można przeczytać powyżej.",
        "guest": "Wypróbuj pierwszy krok bez rejestracji.", "guest_done": "Dobrze! Zaloguj się, by kontynuować lekcję.",
        "guest_wrong": "Prawie! Con leche oznacza „z mlekiem”. Spróbuj ponownie.",
        "register": "Utwórz konto i kontynuuj", "login": "Zaloguj się", "lesson_title": "Hiszpański A1",
        "placeholder": "Napisz po hiszpańsku", "sync_error": "Nie udało się zapisać. Spróbuj ponownie.",
        "local_only": "Na razie zapisano tylko w tej przeglądarce.", "retry": "Spróbuj ponownie",
    },
    "en": {
        "back": "Back to lessons", "continue_lesson": "Continue lesson", "step_choice": "Step 1 of 3 · Choose an answer", "step_write": "Step 2 of 3 · Write your own answer",
        "step_done": "Step 3 of 3 · Summary", "finish": "Finish lesson", "save_phrase": "Save this phrase",
        "save_intro": "This is a separate phrase from the lesson. It does not replace your answer.",
        "privacy": "Self-check: your answer is not sent or graded automatically. The draft stays until you close this tab.",
        "review_title": "Spanish review", "review_due": "Time to review the phrase", "empty": "You haven't saved a phrase yet.",
        "saved_date": "The phrase is saved for Spanish review:", "show_answer": "Show answer", "reviewed": "Mark as reviewed", "again": "Do the lesson again",
        "compare": "Compare with an example", "check": "Check answer", "correct": "Correct. Now make up a phrase of your own.",
        "audio": "Play the dialogue", "audio_slow": "Slower", "audio_label": "Your device generates speech.",
        "audio_unavailable": "No Spanish voice is available. You can read the dialogue above.",
        "guest": "Try the first step without signing up.", "guest_done": "Correct! Sign in to continue the lesson.",
        "guest_wrong": "Almost! Con leche means “with milk”. Try again.",
        "register": "Create an account and continue", "login": "Sign in", "lesson_title": "Spanish A1",
        "placeholder": "Write in Spanish", "sync_error": "Could not save. Try again.",
        "local_only": "For now this is saved in this browser.", "retry": "Try again",
    },
}


def ui_copy():
    return UI.get(interface_language(), UI["ru"])
