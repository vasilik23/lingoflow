"""Small, ordered Spanish A1 and A2 missions; text follows the interface locale."""

from dataclasses import dataclass, field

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
    level: str = "A1"
    checklist: dict[str, tuple[str, ...]] = field(default_factory=dict)
    correct_answers: tuple[str, str] = ("0", "1")

    def localized(self):
        keys = (
            "title", "summary", "dialogue_guide", "start_question", "retry_question",
            "retry_hint", "retry_again", "write_prompt", "write_check", "result", "recall",
        )
        language = interface_language()
        labels = dict(zip(keys, self.copy.get(language, self.copy["ru"]), strict=True))
        labels["write_checklist"] = self.checklist.get(language, self.checklist.get("ru", ()))
        return labels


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
    (("¿Cómo te llamas?", "Me llamo Pablo."), ("Mucho gusto.", "¿Cómo te llamas?")),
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
    correct_answers=("1", "0"),
)
DIRECTIONS = Mission(
    "directions", "spanish-directions-pilot",
    ("Perdona, ¿dónde está la estación?", "Sigue recto y gira a la derecha."),
    (("¿Dónde está la estación?", "¿Dónde está el museo?"), ("Gira a la derecha.", "Gira a la izquierda.")),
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
    correct_answers=("0", "0"),
)

MEETING = Mission(
    "a2-reschedule", "spanish-a2-reschedule",
    ("¿Podemos cambiar la reunión? El martes tengo cita con el médico.",
     "Claro. ¿Te viene bien el miércoles a las cuatro?"),
    (("Tiene que trabajar hasta tarde.", "Tiene cita con el médico."),
     ("El martes a las cuatro.", "El miércoles a las cuatro.")),
    "El martes no puedo porque trabajo hasta tarde. ¿Podemos cambiar la reunión? ¿Te viene bien el jueves a las cinco?",
    "¿Te viene bien el jueves a las cinco?",
    {
        "ru": ("Перенести встречу", "Объясни причину и предложи другое время.",
               "Встреча запланирована на вторник. Посмотри, как собеседники договариваются о новом времени.",
               "Почему нужно перенести встречу?", "Какое новое время предлагают?",
               "Tengo cita con el médico значит «у меня приём у врача». ¿Te viene bien…? помогает узнать, подходит ли предложенное время.",
               "Подсказка: в первой реплике назван старый день, во второй предложен новый.",
               "Во вторник ты не можешь встретиться из-за работы. Напиши 2–3 связанные фразы: попроси перенести встречу, объясни причину и предложи другое время.",
               "", "Теперь ты можешь договориться о переносе встречи.", "Как спросить, удобно ли в четверг в пять?"),
        "pl": ("Przełożenie spotkania", "Podaj powód i zaproponuj inny termin.",
               "Spotkanie jest zaplanowane na wtorek. Zobacz, jak rozmówcy ustalają nowy termin.",
               "Dlaczego trzeba przełożyć spotkanie?", "Jaki nowy termin pada w rozmowie?",
               "Tengo cita con el médico znaczy „mam wizytę u lekarza”. ¿Te viene bien…? pozwala zapytać, czy termin pasuje.",
               "Podpowiedź: pierwsza osoba podaje stary termin, druga proponuje nowy.",
               "We wtorek nie możesz się spotkać z powodu pracy. Napisz 2–3 powiązane zdania: poproś o przełożenie spotkania, wyjaśnij dlaczego i zaproponuj inny termin.",
               "", "Potrafisz teraz ustalić nowy termin spotkania.", "Jak zapytać, czy czwartek o piątej komuś pasuje?"),
        "en": ("Rescheduling a meeting", "Give a reason and suggest a new time.",
               "The meeting is set for Tuesday. See how the two speakers agree on a new time.",
               "Why does the meeting need to be rescheduled?", "What new time is suggested?",
               "Tengo cita con el médico means “I have a doctor's appointment”. Use ¿Te viene bien…? to ask whether a time works.",
               "Hint: the first speaker gives the original day; the second suggests a new one.",
               "You can't meet on Tuesday because of work. Write 2–3 connected sentences asking to reschedule, explaining why and suggesting another time.",
               "", "You can now arrange a new time for a meeting.", "How do you ask if Thursday at five works for someone?"),
    },
    level="A2",
    checklist={
        "ru": ("Есть просьба перенести встречу.", "Причина объяснена с porque.", "Указаны новый день и время."),
        "pl": ("Jest prośba o przełożenie spotkania.", "Podajesz powód z porque.", "Proponujesz konkretny dzień i godzinę."),
        "en": ("You asked to reschedule.", "You gave a reason using porque.", "You suggested a specific day and time."),
    },
    correct_answers=("1", "1"),
)

ORDER = Mission(
    "a2-order-mixup", "spanish-a2-order-mixup",
    ("Disculpe, pedí una sopa y me trajo una ensalada.", "Lo siento. Ahora le traigo la sopa."),
    (("Una sopa.", "Una ensalada."), ("Trae la cuenta.", "Trae el plato que pidió el cliente.")),
    "Disculpe, pedí pollo con arroz, pero me trajo pescado. ¿Podría cambiarlo, por favor?",
    "¿Podría cambiarlo, por favor?",
    {
        "ru": ("Решить проблему с заказом", "Скажи, что принесли не то, и вежливо попроси заменить.",
               "В кафе перепутали заказ. Обрати внимание на разницу между тем, что заказали, и тем, что принесли.",
               "Что принесли по ошибке?", "Как официант решает проблему?",
               "Pedí значит «я заказал». Me trajo здесь значит «вы мне принесли».",
               "Подсказка: Ahora le traigo… значит, что официант сейчас что-то принесёт. Что именно?",
               "Ты заказал курицу с рисом, но принесли рыбу. Напиши 2–3 связанные фразы: вежливо обратись к официанту, объясни ошибку и попроси заменить блюдо.",
               "", "Теперь ты можешь вежливо попросить исправить заказ.", "Как вежливо попросить заменить блюдо?"),
        "pl": ("Pomyłka w zamówieniu", "Wyjaśnij pomyłkę i uprzejmie poproś o wymianę.",
               "W kawiarni pomylono zamówienie. Zwróć uwagę, co zamówiono, a co podano.",
               "Co podano przez pomyłkę?", "Jak kelner rozwiązuje problem?",
               "Pedí to „zamówiłem/zamówiłam”. Me trajo w tej rozmowie oznacza „podał mi pan / podała mi pani”.",
               "Podpowiedź: Ahora le traigo… oznacza, że kelner zaraz coś przyniesie. Co takiego?",
               "Zamówiłeś kurczaka z ryżem, ale podano ci rybę. Napisz 2–3 powiązane zdania: zwróć się uprzejmie do kelnera, wyjaśnij pomyłkę i poproś o wymianę dania.",
               "", "Potrafisz teraz uprzejmie poprosić o poprawienie zamówienia.", "Jak uprzejmie poprosić o wymianę dania?"),
        "en": ("Fixing a wrong order", "Explain the mix-up and politely ask for a replacement.",
               "The café mixed up an order. Notice the difference between what the customer ordered and what arrived.",
               "What did the server bring by mistake?", "How does the server fix the problem?",
               "Pedí means “I ordered”. Here, me trajo means “you brought me”.",
               "Hint: Ahora le traigo… means the server is about to bring something. What is it?",
               "You ordered chicken and rice, but got fish. Write 2–3 connected sentences: address the server politely, explain the mix-up and ask for a replacement.",
               "", "You can now politely ask for an order to be corrected.", "How do you politely ask for the dish to be replaced?"),
    },
    level="A2",
    checklist={
        "ru": ("Есть вежливое обращение.", "Понятно, что заказали и что принесли.", "Есть просьба заменить блюдо."),
        "pl": ("Jest uprzejmy zwrot na początku.", "Wiadomo, co zamówiono i co podano.", "Jest prośba o wymianę dania."),
        "en": ("You opened politely.", "You said what you ordered and what you got.", "You asked for a replacement."),
    },
    correct_answers=("1", "1"),
)

YESTERDAY = Mission(
    "a2-yesterday", "spanish-a2-yesterday",
    ("Ayer perdí el autobús y llegué tarde al trabajo.", "¿Y qué hiciste después?"),
    (("Perdió el autobús.", "Salió tarde del trabajo."),
     ("Después hablé con mi jefe.", "Primero perdí el autobús.")),
    "Ayer perdí las llaves y llamé a mi vecino. Al final, las encontré en la bolsa.",
    "Al final, las encontré en la bolsa.",
    {
        "ru": ("Рассказать, что случилось вчера", "Свяжи несколько событий в короткий рассказ.",
               "Человек рассказывает, как опоздал на работу. Посмотри, как собеседник спрашивает, что было дальше.",
               "Почему человек опоздал?", "Какая фраза отвечает на вопрос «Что ты сделал потом?»",
               "Perdí el autobús значит «я пропустил автобус». Después помогает перейти к следующему событию.",
               "Подсказка: primero значит «сначала», а después — «потом».",
               "Вчера у тебя потерялись ключи. Ты позвонил соседу, а потом нашёл ключи в сумке. Расскажи об этом в 2–3 связанных фразах.",
               "", "Теперь ты можешь рассказать короткую историю о вчерашнем дне.", "Как сказать: «В итоге я нашёл их (ключи) в сумке»?"),
        "pl": ("Opowiadanie o tym, co było wczoraj", "Połącz kilka zdarzeń w krótką historię.",
               "Ktoś opowiada, jak spóźnił się do pracy. Zobacz, jak rozmówca pyta o to, co było dalej.",
               "Dlaczego ta osoba się spóźniła?", "Które zdanie odpowiada na pytanie „Co zrobiłeś później?”",
               "Perdí el autobús oznacza „nie zdążyłem na autobus”. Después pozwala przejść do następnego zdarzenia.",
               "Podpowiedź: primero to „najpierw”, a después to „później”.",
               "Wczoraj zgubiłeś klucze, zadzwoniłeś do sąsiada, a potem znalazłeś klucze w torbie. Opowiedz o tym w 2–3 powiązanych zdaniach.",
               "", "Potrafisz teraz opowiedzieć krótką historię o wczorajszym dniu.", "Jak powiedzieć „W końcu znalazłem je (klucze) w torbie”?"),
        "en": ("Telling a story about yesterday", "Connect several events in a short story.",
               "Someone says why they were late for work. Notice how the other person asks what happened next.",
               "Why was the speaker late?", "Which sentence answers “What did you do next?”",
               "Perdí el autobús means “I missed the bus”. Use después to move on to the next event.",
               "Hint: primero means “first”, while después means “afterwards”.",
               "Yesterday you lost your keys, called a neighbor and then found the keys in your bag. Tell the story in 2–3 connected sentences.",
               "", "You can now tell a short story about what happened yesterday.", "How do you say “In the end I found them (the keys) in my bag”?"),
    },
    level="A2",
    checklist={
        "ru": ("События описаны в прошедшем времени.", "Понятно, что было сначала, а что потом.", "Есть связка después или al final."),
        "pl": ("Zdarzenia są opisane w czasie przeszłym.", "Kolejność zdarzeń jest jasna.", "Używasz łącznika después lub al final."),
        "en": ("You used the past tense for the events.", "The events are in a clear order.", "You used a connector like después or al final."),
    },
    correct_answers=("0", "0"),
)

LESSONS = (CAFE, INTRODUCTIONS, DIRECTIONS, MEETING, ORDER, YESTERDAY)
BY_ID = {lesson.id: lesson for lesson in LESSONS}

# One takeaway for the initial question and one for the recovery question.
ANSWER_FEEDBACK = {
    "cafe": {
        "ru": ("Con leche значит «с молоком». Café solo подадут без молока.",
               "Con limón значит «с лимоном». Con добавляет к заказу то, что названо дальше."),
        "pl": ("Con leche znaczy „z mlekiem”. Café solo podaje się bez mleka.",
               "Con limón znaczy „z cytryną”. Con pokazuje, co ma być dodane do zamówienia."),
        "en": ("Con leche means “with milk”. Café solo is served without milk.",
               "Con limón means “with lemon”. Use con to say what you want added."),
    },
    "introductions": {
        "ru": ("Me llamo Pablo значит «Меня зовут Пабло». ¿Cómo te llamas? спрашивает имя собеседника.",
               "Mucho gusto значит «Приятно познакомиться». Так можно ответить после знакомства."),
        "pl": ("Me llamo Pablo znaczy „Mam na imię Pablo”. ¿Cómo te llamas? to pytanie o imię rozmówcy.",
               "Mucho gusto znaczy „Miło cię poznać”. Tak możesz odpowiedzieć, gdy ktoś się przedstawia."),
        "en": ("Me llamo Pablo means “My name is Pablo”. ¿Cómo te llamas? asks the other person's name.",
               "Mucho gusto means “Nice to meet you”. You can say it after someone introduces themselves."),
    },
    "directions": {
        "ru": ("La estación значит «вокзал», а el museo значит «музей». ¿Dónde está…? спрашивает, где находится место.",
               "A la derecha значит «направо», а a la izquierda значит «налево»."),
        "pl": ("La estación to „dworzec”, a el museo to „muzeum”. ¿Dónde está…? to pytanie o położenie miejsca.",
               "A la derecha znaczy „w prawo”. A la izquierda znaczy „w lewo”."),
        "en": ("La estación means “the station”, not “the museum”. ¿Dónde está…? asks where a place is.",
               "A la derecha means “to the right”. A la izquierda means “to the left”."),
    },
    "a2-reschedule": {
        "ru": ("Tengo cita con el médico значит «У меня приём у врача». Это причина переноса.",
               "El miércoles a las cuatro значит «в среду в четыре». Вторник был исходным днём встречи."),
        "pl": ("Tengo cita con el médico znaczy „Mam wizytę u lekarza”. To powód przełożenia spotkania.",
               "El miércoles a las cuatro to „w środę o czwartej”. Wtorek był pierwotnym terminem."),
        "en": ("Tengo cita con el médico means “I have a doctor's appointment”. That's why the meeting has to move.",
               "El miércoles a las cuatro means “Wednesday at four”. Tuesday was the original day."),
    },
    "a2-order-mixup": {
        "ru": ("Pedí una sopa: клиент заказал суп. Me trajo una ensalada: ему принесли салат.",
               "Ahora le traigo la sopa значит «Сейчас принесу вам суп». Официант заменит блюдо."),
        "pl": ("Pedí una sopa: klient zamówił zupę. Me trajo una ensalada: podano mu sałatkę.",
               "Ahora le traigo la sopa znaczy „Zaraz podam panu/pani zupę”. Kelner wymieni danie."),
        "en": ("Pedí una sopa: the customer ordered soup. Me trajo una ensalada: the server brought a salad.",
               "Ahora le traigo la sopa means “I'll bring you the soup now”. The server is replacing the dish."),
    },
    "a2-yesterday": {
        "ru": ("Perdí el autobús значит «Я пропустил автобус». Поэтому человек опоздал на работу.",
               "Después значит «потом». Фраза Después hablé con mi jefe рассказывает, что случилось дальше."),
        "pl": ("Perdí el autobús znaczy „Nie zdążyłem na autobus”. Dlatego ta osoba spóźniła się do pracy.",
               "Después znaczy „później”. Zdanie Después hablé con mi jefe opisuje, co wydarzyło się potem."),
        "en": ("Perdí el autobús means “I missed the bus”. That's why the speaker was late for work.",
               "Después means “next” or “afterwards”. Después hablé con mi jefe tells us what happened next."),
    },
}


def answer_feedback(lesson, question):
    index = {"start": 0, "retry": 1}.get(question)
    if index is None:
        return ""
    translations = ANSWER_FEEDBACK[lesson.id]
    return translations.get(interface_language(), translations["ru"])[index]


UI = {
    "ru": {
        "back": "К урокам", "continue_lesson": "Продолжить урок", "step_choice": "Шаг 1 из 3 · Выбери ответ", "step_write": "Шаг 2 из 3 · Напиши свой ответ",
        "step_done": "Шаг 3 из 3 · Итог", "finish": "Закончить урок", "save_phrase": "Сохранить эту фразу",
        "save_intro": "Это отдельная фраза из урока. Она не заменяет твой ответ.",
        "privacy": "Самопроверка: ответ не отправляется и не оценивается автоматически. Черновик хранится только до закрытия вкладки.",
        "review_title": "Испанское повторение", "review_due": "Пора повторить фразу", "empty": "Пока нет сохранённой фразы.",
        "saved_date": "Фраза сохранена для повторения:", "show_answer": "Показать ответ", "reviewed": "Повторил", "again": "Пройти ещё раз",
        "compare": "Сравнить с примером", "check": "Проверить ответ", "correct_label": "Верно.", "write_next": "Теперь составь свою фразу.",
        "audio": "Прослушать диалог", "audio_phrase": "Прослушать фразу", "audio_slow": "Медленнее", "audio_label": "Сначала послушай. Если нужно, открой текст диалога.",
        "transcript": "Текст диалога",
        "next_lesson": "Следующий урок", "resume_lesson": "Продолжить начатый урок", "to_practice": "К практике", "level_done": "Все уроки этого уровня пройдены",
        "audio_unavailable": "Не удалось воспроизвести запись. Попробуй ещё раз.",
        "guest": "Попробуй первый шаг без регистрации.", "guest_done": "Верно! После входа можно продолжить урок.",
        "guest_wrong": "Почти! Обрати внимание на con leche — «с молоком» и попробуй ещё раз.",
        "register": "Создать аккаунт и продолжить", "login": "Войти", "lesson_title": "Испанский {level}",
        "placeholder": "Напиши по-испански", "sync_error": "Не удалось сохранить. Попробуй ещё раз.",
        "local_only": "Пока хранится в этом браузере.", "retry": "Попробуй ещё раз",
        "switch_to_spanish": "Переключиться на испанский",
        "empty_draft_notice": "Поле пока пустое. Напиши свой вариант выше или нажми ещё раз, чтобы закончить без ответа.",
        "finish_anyway": "Закончить без ответа",
    },
    "pl": {
        "back": "Do lekcji", "continue_lesson": "Kontynuuj lekcję", "step_choice": "Krok 1 z 3 · Wybierz odpowiedź", "step_write": "Krok 2 z 3 · Napisz własną odpowiedź",
        "step_done": "Krok 3 z 3 · Podsumowanie", "finish": "Zakończ lekcję", "save_phrase": "Zapisz ten zwrot",
        "save_intro": "To osobny zwrot z lekcji. Nie zastępuje twojej odpowiedzi.",
        "privacy": "Samodzielna ocena: tekst nie jest wysyłany ani oceniany automatycznie. Szkic znika po zamknięciu karty.",
        "review_title": "Powtórka hiszpańskiego", "review_due": "Czas powtórzyć zwrot", "empty": "Nie masz jeszcze zapisanego zwrotu.",
        "saved_date": "Zwrot jest zapisany do powtórki:", "show_answer": "Pokaż odpowiedź", "reviewed": "Oznacz jako powtórzone", "again": "Przejdź ponownie",
        "compare": "Porównaj z przykładem", "check": "Sprawdź odpowiedź", "correct_label": "Dobrze.", "write_next": "Teraz ułóż własne zdanie.",
        "audio": "Odtwórz dialog", "audio_phrase": "Odtwórz zwrot", "audio_slow": "Wolniej", "audio_label": "Najpierw posłuchaj. W razie potrzeby otwórz tekst dialogu.",
        "transcript": "Tekst dialogu",
        "next_lesson": "Następna lekcja", "resume_lesson": "Wróć do rozpoczętej lekcji", "to_practice": "Do ćwiczeń", "level_done": "Wszystkie lekcje na tym poziomie są ukończone",
        "audio_unavailable": "Nie udało się odtworzyć nagrania. Spróbuj ponownie.",
        "guest": "Wypróbuj pierwszy krok bez rejestracji.", "guest_done": "Dobrze! Zaloguj się, by kontynuować lekcję.",
        "guest_wrong": "Prawie! Con leche oznacza „z mlekiem”. Spróbuj ponownie.",
        "register": "Utwórz konto i kontynuuj", "login": "Zaloguj się", "lesson_title": "Hiszpański {level}",
        "placeholder": "Napisz po hiszpańsku", "sync_error": "Nie udało się zapisać. Spróbuj ponownie.",
        "local_only": "Na razie zapisano tylko w tej przeglądarce.", "retry": "Spróbuj ponownie",
        "switch_to_spanish": "Przełącz na hiszpański",
        "empty_draft_notice": "Pole jest jeszcze puste. Napisz własną odpowiedź powyżej lub kliknij ponownie, aby zakończyć bez odpowiedzi.",
        "finish_anyway": "Zakończ bez odpowiedzi",
    },
    "en": {
        "back": "Back to lessons", "continue_lesson": "Continue lesson", "step_choice": "Step 1 of 3 · Choose an answer", "step_write": "Step 2 of 3 · Write your own answer",
        "step_done": "Step 3 of 3 · Summary", "finish": "Finish lesson", "save_phrase": "Save this phrase",
        "save_intro": "This is a separate phrase from the lesson. It does not replace your answer.",
        "privacy": "Self-check: your answer is not sent or graded automatically. The draft stays until you close this tab.",
        "review_title": "Spanish review", "review_due": "Time to review the phrase", "empty": "You haven't saved a phrase yet.",
        "saved_date": "The phrase is saved for Spanish review:", "show_answer": "Show answer", "reviewed": "Mark as reviewed", "again": "Do the lesson again",
        "compare": "Compare with an example", "check": "Check answer", "correct_label": "Correct.", "write_next": "Now make up a phrase of your own.",
        "audio": "Play the dialogue", "audio_phrase": "Play the phrase", "audio_slow": "Slower", "audio_label": "Listen first. Open the transcript if you need it.",
        "transcript": "Dialogue transcript",
        "next_lesson": "Next lesson", "resume_lesson": "Resume lesson", "to_practice": "Go to Practice", "level_done": "You’ve finished all lessons at this level",
        "audio_unavailable": "Could not play the recording. Try again.",
        "guest": "Try the first step without signing up.", "guest_done": "Correct! Sign in to continue the lesson.",
        "guest_wrong": "Almost! Con leche means “with milk”. Try again.",
        "register": "Create an account and continue", "login": "Sign in", "lesson_title": "Spanish {level}",
        "placeholder": "Write in Spanish", "sync_error": "Could not save. Try again.",
        "local_only": "For now this is saved in this browser.", "retry": "Try again",
        "switch_to_spanish": "Switch to Spanish",
        "empty_draft_notice": "The box is still empty. Write your answer above, or click again to finish without writing.",
        "finish_anyway": "Finish without writing",
    },
}


def ui_copy(lesson=CAFE):
    language = interface_language()
    ui = dict(UI.get(language, UI["ru"]))
    ui["lesson_title"] = ui["lesson_title"].format(level=lesson.level)
    if lesson.level != "A1":
        ui["write_next"] = {
            "ru": "Теперь напиши свой ответ.",
            "pl": "Teraz napisz własną odpowiedź.",
            "en": "Now write your own response.",
        }.get(language, "Теперь напиши свой ответ.")
    return ui
