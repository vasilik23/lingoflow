"""Small, ordered Spanish A1 and A2 missions; text follows the interface locale."""

from dataclasses import dataclass, field

from django.utils.translation import get_language


@dataclass(frozen=True)
class Mission:
    id: str
    route: str
    dialogue_es: tuple[str, str]
    choice_groups: tuple[tuple[str, ...], tuple[str, ...]]
    answer: str
    phrase: str
    copy: dict[str, tuple[str, ...]]
    level: str = "A1"
    checklist: dict[str, tuple[str, ...]] = field(default_factory=dict)
    correct_answers: tuple[str, str] = ("0", "1")
    grammar_note: dict[str, str] = field(default_factory=dict)
    vocab: dict[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)

    def localized(self):
        keys = (
            "title", "summary", "dialogue_guide", "start_question", "retry_question",
            "retry_hint", "retry_again", "write_prompt", "write_check", "result", "recall",
        )
        language = interface_language()
        labels = dict(zip(keys, self.copy.get(language, self.copy["ru"]), strict=True))
        labels["write_checklist"] = self.checklist.get(language, self.checklist.get("ru", ()))
        labels["grammar_note"] = self.grammar_note.get(language, self.grammar_note.get("ru", ""))
        labels["vocab"] = self.vocab.get(language, self.vocab.get("ru", ()))
        return labels


def interface_language():
    return (get_language() or "ru").split("-", 1)[0]


CAFE = Mission(
    "cafe", "spanish-cafe-pilot",
    ("Hola, ¿qué te pongo?", "Un café con leche, por favor."),
    (("Un café con leche, por favor.", "Un café solo, por favor.", "Un vaso de agua, por favor."),
     ("Un té solo, por favor.", "Un té con limón, por favor.", "Un café con leche, por favor.")),
    "Un té y un vaso de agua, por favor.", "Un café con leche, por favor.",
    {
        "ru": ("Заказать в кафе", "Закажи напиток и попроси стакан воды.",
               "Привет! Что тебе подать?", "Что заказал посетитель?", "Как заказать чай с лимоном?",
               "Café solo здесь означает чёрный кофе, без молока. Con значит «с»: con leche — с молоком, con limón — с лимоном.",
               "Подсказка: лимон нужно добавить, а не убрать.", "Попроси чай и стакан воды.",
               "Проверь, что попросил и чай, и воду.", "Теперь ты можешь сделать простой заказ.",
               "Как попросить кофе с молоком?"),
        "pl": ("Zamówienie w kawiarni", "Zamów coś do picia i poproś o szklankę wody.",
               "Cześć! Co podać?", "Co zamówił klient?", "Jak zamówić herbatę z cytryną?",
               "Café solo oznacza tu czarną kawę bez mleka. Con znaczy „z”: con leche to z mlekiem, a con limón to z cytryną.",
               "Podpowiedź: wybierz herbatę z cytryną, nie samą herbatę.", "Poproś o herbatę i szklankę wody.",
               "Sprawdź, czy prosisz zarówno o herbatę, jak i o wodę.", "Teraz potrafisz złożyć proste zamówienie.",
               "Jak poprosić o kawę z mlekiem?"),
        "en": ("Ordering at a café", "Order a drink and ask for a glass of water.",
               "Hi! What can I get you?", "What did the customer order?", "How do you order tea with lemon?",
               "Café solo means black coffee without milk. Con means “with”: con leche means with milk, and con limón means with lemon.",
               "Hint: choose the tea with lemon, not the plain tea.", "Ask for tea and a glass of water.",
               "Check that you asked for both tea and water.", "You can now place a simple order.",
               "How do you ask for coffee with milk?"),
    },
    grammar_note={
        "ru": "Артикль un/una обозначает «один» при заказе (un café, un vaso de agua). Предлог con добавляет ингредиент: con leche — с молоком, con limón — с лимоном. Вежливая просьба завершается словами por favor.",
        "pl": "Rodzajnik un/una oznacza „jeden / jedną” przy zamawianiu (un café, un vaso de agua). Przyimek con dodaje składnik: con leche — z mlekiem, con limón — z cytryną. Uprzejmą prośbę kończy zwrot por favor.",
        "en": "Use un/una (“a/one”) when ordering (un café, un vaso de agua). The preposition con adds an ingredient: con leche (with milk), con limón (with lemon). Add por favor at the end to keep the request polite.",
    },
    vocab={
        "ru": (
            ("¿Qué te pongo?", "Что тебе подать?"),
            ("un café con leche", "кофе с молоком"),
            ("un café solo", "чёрный кофе (без молока)"),
            ("un vaso de agua", "стакан воды"),
            ("por favor", "пожалуйста (при просьбе)"),
        ),
        "pl": (
            ("¿Qué te pongo?", "Co ci podać?"),
            ("un café con leche", "kawa z mlekiem"),
            ("un café solo", "czarna kawa (bez mleka)"),
            ("un vaso de agua", "szklanka wody"),
            ("por favor", "proszę (przy prośbie)"),
        ),
        "en": (
            ("¿Qué te pongo?", "What can I get you?"),
            ("un café con leche", "coffee with milk"),
            ("un café solo", "black coffee (no milk)"),
            ("un vaso de agua", "a glass of water"),
            ("por favor", "please"),
        ),
    },
)
INTRODUCTIONS = Mission(
    "introductions", "spanish-introductions-pilot",
    ("Hola, me llamo Ana. ¿Cómo te llamas?", "Me llamo Pablo. Mucho gusto."),
    (("Ana", "Pablo", "Marta"),
     ("Mucho gusto.", "¿Cómo te llamas?", "Me llamo Ana.")),
    "Hola, me llamo Marta. Mucho gusto.", "Hola, me llamo Ana.",
    {
        "ru": ("Познакомиться", "Назови своё имя и вежливо поприветствуй собеседника.",
               "Привет, меня зовут Ана. А как тебя зовут?", "Как зовут второго собеседника?",
               "Как сказать «Приятно познакомиться»?",
               "Me llamo значит «меня зовут», а ¿Cómo te llamas? — «как тебя зовут?».",
               "Подсказка: сейчас не нужно спрашивать имя собеседника.", "Поприветствуй собеседника, представься как Марта и скажи, что рада знакомству.",
               "Проверь, что поздоровался, назвал имя и сказал «приятно познакомиться».", "Теперь ты можешь представиться по-испански.",
               "Как сказать «Привет, меня зовут Ана»?"),
        "pl": ("Poznawanie się", "Podaj swoje imię i uprzejmie przywitaj rozmówcę.",
               "Cześć, mam na imię Ana. A ty jak masz na imię?", "Jak ma na imię drugi rozmówca?",
               "Jak powiedzieć „Miło cię poznać”?",
               "Me llamo znaczy „mam na imię”, a ¿Cómo te llamas? to pytanie „jak masz na imię?”.",
               "Podpowiedź: tym razem nie pytasz o imię.", "Przywitaj się, przedstaw jako Marta i powiedz „miło cię poznać”.",
               "Sprawdź, czy jest powitanie, imię i uprzejme zakończenie.", "Teraz potrafisz się przedstawić po hiszpańsku.",
               "Jak powiedzieć „Cześć, mam na imię Ana”?"),
        "en": ("Introducing yourself", "Say your name and greet someone politely.",
               "Hi, my name is Ana. What's your name?", "What is the second speaker’s name?",
               "How do you say “Nice to meet you”?",
               "Me llamo means “my name is”, and ¿Cómo te llamas? means “what’s your name?”.",
               "Hint: you aren't asking for the other person's name this time.", "Say hello, introduce yourself as Marta, and say “nice to meet you”.",
               "Check for a greeting, your name and a polite line.", "You can now introduce yourself in Spanish.",
               "How do you say “Hi, my name is Ana”?"),
    },
    correct_answers=("1", "0"),
    grammar_note={
        "ru": "Возвратный глагол llamarse меняется по лицам: me llamo — меня зовут, te llamas — тебя зовут. В испанских вопросах ставится перевёрнутый знак ¿ в начале и обычный ? в конце.",
        "pl": "Czasownik zwrotny llamarse odmienia się przez osoby: me llamo — mam na imię, te llamas — masz na imię. Pytania po hiszpańsku otwiera odwrócony znak ¿, a zamyka zwykły ?.",
        "en": "The reflexive verb llamarse changes by person: me llamo (my name is), te llamas (your name is). Spanish questions open with ¿ and close with ?.",
    },
    vocab={
        "ru": (
            ("Hola", "Привет / Здравствуйте"),
            ("Me llamo…", "Меня зовут…"),
            ("¿Cómo te llamas?", "Как тебя зовут?"),
            ("Mucho gusto.", "Приятно познакомиться."),
        ),
        "pl": (
            ("Hola", "Cześć / Dzień dobry"),
            ("Me llamo…", "Mam na imię…"),
            ("¿Cómo te llamas?", "Jak masz na imię?"),
            ("Mucho gusto.", "Miło cię poznać."),
        ),
        "en": (
            ("Hola", "Hello / Hi"),
            ("Me llamo…", "My name is…"),
            ("¿Cómo te llamas?", "What’s your name?"),
            ("Mucho gusto.", "Nice to meet you."),
        ),
    },
)
DIRECTIONS = Mission(
    "directions", "spanish-directions-pilot",
    ("Perdona, ¿dónde está la estación?", "Sigue recto y gira a la derecha."),
    (("El museo", "La panadería", "La estación"),
     ("Gira a la derecha.", "Gira a la izquierda.", "Sigue todo recto.")),
    "Perdona, ¿dónde está el museo?", "Perdona, ¿dónde está la estación?",
    {
        "ru": ("Спросить дорогу", "Найди вокзал и пойми короткую подсказку о дороге.",
               "Извини, где вокзал?", "Какое место ищет прохожий?", "Как сказать «Поверни направо»?",
               "La estación — вокзал, а el museo — музей. Для вопроса «где находится?» используй ¿Dónde está…?",
               "Подсказка: derecha — направо, izquierda — налево.", "Извинись и спроси, где музей.",
               "Проверь вежливое начало и название места.", "Теперь ты можешь спросить дорогу.",
               "Как сказать «Извини, где вокзал»?"),
        "pl": ("Pytanie o drogę", "Zapytaj o dworzec i zrozum krótką wskazówkę.",
               "Przepraszam, gdzie jest dworzec?", "Jakiego miejsca szuka przechodzień?", "Jak powiedzieć „Skręć w prawo”?",
               "La estación to dworzec, a el museo to muzeum. Aby zapytać, gdzie coś jest, użyj ¿Dónde está…?",
               "Podpowiedź: derecha to w prawo, a izquierda to w lewo.", "Zacznij od „przepraszam” i zapytaj, gdzie jest muzeum.",
               "Sprawdź uprzejmy początek i nazwę miejsca.", "Teraz potrafisz zapytać o drogę.",
               "Jak powiedzieć „Przepraszam, gdzie jest dworzec”?"),
        "en": ("Asking for directions", "Ask where the station is and understand a short direction.",
               "Excuse me, where is the station?", "What place is the speaker looking for?", "How do you say “Turn right”?",
               "La estación is the station, while el museo is the museum. Use ¿Dónde está…? to ask where something is.",
               "Hint: derecha is right, and izquierda is left.", "Say “excuse me” and ask where the museum is.",
               "Check that you started politely and asked for the right place.", "You can now ask for directions.",
               "How do you say “Excuse me, where is the station”?"),
    },
    correct_answers=("2", "0"),
    grammar_note={
        "ru": "Для местоположения используется глагол estar: ¿Dónde está…? («Где находится…?»). Артикль показывает род существительного: la estación (ж. р.), el museo (м. р.). Указания пути часто звучат в повелительном наклонении: sigue, gira.",
        "pl": "Do określenia położenia używamy czasownika estar: ¿Dónde está…? („Gdzie jest…?”). Rodzajnik wskazuje rodzaj rzeczownika: la estación (r. ż.), el museo (r. m.). Wskazówki trasy często mają tryb rozkazujący: sigue, gira.",
        "en": "Use estar to ask about location: ¿Dónde está…? (“Where is…?”). Notice noun gender in the article: la estación (feminine), el museo (masculine). Directions often use imperative verbs: sigue (go straight), gira (turn).",
    },
    vocab={
        "ru": (
            ("Perdona,", "Извини,"),
            ("¿Dónde está…?", "Где находится…?"),
            ("la estación", "вокзал / станция"),
            ("sigue recto", "иди прямо"),
            ("gira a la derecha / izquierda", "поверни направо / налево"),
        ),
        "pl": (
            ("Perdona,", "Przepraszam,"),
            ("¿Dónde está…?", "Gdzie jest…?"),
            ("la estación", "dworzec / stacja"),
            ("sigue recto", "idź prosto"),
            ("gira a la derecha / izquierda", "skręć w prawo / w lewo"),
        ),
        "en": (
            ("Perdona,", "Excuse me,"),
            ("¿Dónde está…?", "Where is…?"),
            ("la estación", "the station"),
            ("sigue recto", "go straight"),
            ("gira a la derecha / izquierda", "turn right / left"),
        ),
    },
)

SHOPPING = Mission(
    "shopping", "spanish-shopping-pilot",
    ("Buenos días. ¿Qué desea?", "Quisiera una barra de pan, por favor. ¿Cuánto cuesta?"),
    (("Un kilo de manzanas", "Una barra de pan", "Un vaso de agua"),
     ("Quisiera fruta, por favor.", "¿Dónde está la fruta?", "¿Cuánto cuesta la fruta?")),
    "Quisiera un kilo de manzanas, por favor. ¿Cuánto cuesta?", "Quisiera una barra de pan, por favor.",
    {
        "ru": ("Покупки в магазине", "Купи хлеб или фрукты и спроси цену.",
               "Доброе утро. Что вы желаете?", "Что хочет купить посетитель?", "Как спросить, сколько стоят фрукты?",
               "Quisiera значит «я хотел(а) бы» — это вежливый способ попросить товар. ¿Cuánto cuesta…? спрашивает цену.",
               "Подсказка: для вопроса о цене используй ¿Cuánto cuesta…?, а не ¿Dónde está…?",
               "Вежливо попроси килограмм яблок и спроси, сколько это стоит.",
               "Проверь, что использовал(а) вежливую просьбу Quisiera… и спросил(а) цену.",
               "Теперь ты можешь сделать простую покупку и узнать цену.",
               "Как вежливо попросить батон хлеба?"),
        "pl": ("Zakupy w sklepie", "Kup chleb lub owoce i zapytaj o cenę.",
               "Dzień dobry. Czym mogę służyć?", "Co klient chce kupić?", "Jak zapytać, ile kosztują owoce?",
               "Quisiera oznacza „chciałbym / chciałabym” — to uprzejmy sposób na poproszenie o produkt. ¿Cuánto cuesta…? pyta o cenę.",
               "Podpowiedź: do pytania o cenę użyj ¿Cuánto cuesta…?, a nie ¿Dónde está…?",
               "Poproś uprzejmie o kilogram jabłek i zapytaj, ile to kosztuje.",
               "Sprawdź, czy użyłeś/użyłaś uprzejmego Quisiera… i pytania o cenę.",
               "Teraz potrafisz zrobić proste zakupy i zapytać o cenę.",
               "Jak uprzejmie poprosić o bagietkę chleba?"),
        "en": ("Shopping at a local shop", "Buy bread or fruit and ask for the price.",
               "Good morning. What would you like?", "What does the customer want to buy?", "How do you ask how much the fruit costs?",
               "Quisiera means “I would like” — a polite way to ask for an item. Use ¿Cuánto cuesta…? to ask the price.",
               "Hint: use ¿Cuánto cuesta…? to ask the price, not ¿Dónde está…?",
               "Politely ask for a kilo of apples and ask how much it costs.",
               "Check that you used the polite request Quisiera… and asked for the price.",
               "You can now make a simple purchase and ask the price.",
               "How do you politely ask for a loaf of bread?"),
    },
    correct_answers=("1", "2"),
    grammar_note={
        "ru": "Форма quisiera («я хотел бы / хотела бы») звучит в магазине мягче и вежливее, чем quiero. Для вопроса о цене одного предмета или суммы используй ¿Cuánto cuesta…?, а для нескольких предметов — ¿Cuánto cuestan…?.",
        "pl": "Forma quisiera („chciałbym / chciałabym”) brzmi w sklepie uprzejmiej niż quiero. Pytając o cenę jednej rzeczy lub całości, użyj ¿Cuánto cuesta…?, a dla kilku rzeczy — ¿Cuánto cuestan…?.",
        "en": "Quisiera (“I would like”) sounds softer and more polite in a shop than quiero. Use ¿Cuánto cuesta…? for one item or the total, and ¿Cuánto cuestan…? for plural items.",
    },
    vocab={
        "ru": (
            ("¿Qué desea?", "Что вы желаете?"),
            ("Quisiera…", "Я хотел(а) бы…"),
            ("una barra de pan", "батон хлеба"),
            ("un kilo de manzanas", "килограмм яблок"),
            ("¿Cuánto cuesta?", "Сколько это стоит?"),
        ),
        "pl": (
            ("¿Qué desea?", "Czym mogę służyć?"),
            ("Quisiera…", "Chciałbym / Chciałabym…"),
            ("una barra de pan", "bagietka / bochenek chleba"),
            ("un kilo de manzanas", "kilogram jabłek"),
            ("¿Cuánto cuesta?", "Ile to kosztuje?"),
        ),
        "en": (
            ("¿Qué desea?", "What would you like?"),
            ("Quisiera…", "I would like…"),
            ("una barra de pan", "a loaf of bread"),
            ("un kilo de manzanas", "a kilo of apples"),
            ("¿Cuánto cuesta?", "How much does it cost?"),
        ),
    },
)

TIME_TRANSPORT = Mission(
    "time-transport", "spanish-time-transport-pilot",
    ("Buenos días. ¿A qué hora sale el tren?", "Sale a las diez y media. ¿Quiere un billete de ida?"),
    (("A las diez y media", "A las diez", "A las once y media"),
     ("Un billete de ida y vuelta, por favor.", "Un billete de ida, por favor.", "El tren sale a las diez.")),
    "¿A qué hora sale el autobús? Un billete de ida, por favor.", "Un billete de ida, por favor.",
    {
        "ru": ("Время и билет на транспорт", "Узнай время отправления и купи билет на поезд или автобус.",
               "Добрый день. Во сколько отправляется поезд?", "Во сколько отправляется поезд по словам собеседника?", "Как попросить билет в одну сторону?",
               "¿A qué hora…? спрашивает «во сколько…?», а un billete de ida — это билет в одну сторону.",
               "Подсказка: de ida y vuelta значит «туда и обратно», а нужен билет только в одну сторону.",
               "Спроси, во сколько отправляется автобус, и попроси билет в одну сторону.",
               "Проверь вопрос о времени отправления и просьбу о билете в одну сторону.",
               "Теперь ты можешь уточнить расписание и купить билет.",
               "Как попросить билет в одну сторону?"),
        "pl": ("Godzina i bilet na transport", "Zapytaj o godzinę odjazdu i kup bilet na pociąg lub autobus.",
               "Dzień dobry. O której godzinie odjeżdża pociąg?", "O której odjeżdża pociąg w tym dialogu?", "Jak poprosić o bilet w jedną stronę?",
               "¿A qué hora…? znaczy „o której godzinie…?”, a un billete de ida to bilet w jedną stronę.",
               "Podpowiedź: de ida y vuelta oznacza „tam i z powrotem”, a chodzi o bilet w jedną stronę.",
               "Zapytaj, o której odjeżdża autobus, i poproś o bilet w jedną stronę.",
               "Sprawdź pytanie o godzinę odjazdu i prośbę o bilet w jedną stronę.",
               "Teraz potrafisz sprawdzić rozkład i kupić bilet.",
               "Jak poprosić o bilet w jedną stronę?"),
        "en": ("Departure times and tickets", "Ask when a train or bus leaves and buy a ticket.",
               "Good morning. What time does the train leave?", "What time does the train leave in the dialogue?", "How do you ask for a one-way ticket?",
               "¿A qué hora…? asks “at what time…?”, and un billete de ida is a one-way ticket.",
               "Hint: de ida y vuelta means round-trip; choose the one-way ticket.",
               "Ask what time the bus leaves and ask for a one-way ticket.",
               "Check that you asked for the departure time and a one-way ticket.",
               "You can now check departure times and buy a ticket.",
               "How do you ask for a one-way ticket?"),
    },
    correct_answers=("0", "1"),
    grammar_note={
        "ru": "Чтобы спросить время события, используй ¿A qué hora…? и ответ с a la / a las (a las diez y media — в половине одиннадцатого). В Испании билет на поезд или автобус — un billete: de ida (в одну сторону) или de ida y vuelta (туда и обратно).",
        "pl": "Aby zapytać o godzinę wydarzenia, użyj ¿A qué hora…? i odpowiedz przez a la / a las (a las diez y media — o dziesiątej trzydzieści). W Hiszpanii bilet na pociąg lub autobus to un billete: de ida (w jedną stronę) albo de ida y vuelta (tam i z powrotem).",
        "en": "Use ¿A qué hora…? to ask when something happens, and answer with a la / a las (a las diez y media = at 10:30). In Spain, a train or bus ticket is un billete: de ida (one-way) or de ida y vuelta (round-trip).",
    },
    vocab={
        "ru": (
            ("¿A qué hora…?", "Во сколько…?"),
            ("sale el tren / el autobús", "отправляется поезд / автобус"),
            ("a las diez y media", "в половине одиннадцатого (10:30)"),
            ("un billete de ida", "билет в одну сторону"),
            ("de ida y vuelta", "туда и обратно"),
        ),
        "pl": (
            ("¿A qué hora…?", "O której godzinie…?"),
            ("sale el tren / el autobús", "odjeżdża pociąg / autobus"),
            ("a las diez y media", "o dziesiątej trzydzieści"),
            ("un billete de ida", "bilet w jedną stronę"),
            ("de ida y vuelta", "tam i z powrotem"),
        ),
        "en": (
            ("¿A qué hora…?", "At what time…?"),
            ("sale el tren / el autobús", "the train / bus leaves"),
            ("a las diez y media", "at half past ten"),
            ("un billete de ida", "a one-way ticket"),
            ("de ida y vuelta", "round-trip / return"),
        ),
    },
)

MEETING = Mission(
    "a2-reschedule", "spanish-a2-reschedule",
    ("¿Podemos cambiar la reunión? El martes tengo cita con el médico.",
     "Claro. ¿Te viene bien el miércoles a las cuatro?"),
    (("Tiene que trabajar hasta tarde.", "Tiene cita con el médico.", "Está de viaje el martes."),
     ("El martes a las cuatro.", "El jueves a las cinco.", "El miércoles a las cuatro.")),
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
    correct_answers=("1", "2"),
    grammar_note={
        "ru": "Конструкция poder + инфинитив выражает просьбу или возможность: ¿Podemos cambiar…? («Можем ли мы перенести…?»). Перед днём недели ставится артикль el (el martes — во вторник), а перед часом — a las (a las cuatro).",
        "pl": "Konstrukcja poder + bezokolicznik wyraża prośbę lub możliwość: ¿Podemos cambiar…? („Czy możemy przełożyć…?”). Przed dniem tygodnia stoi rodzajnik el (el martes — we wtorek), a przed godziną a las (a las cuatro).",
        "en": "Use poder + infinitive to ask or express possibility: ¿Podemos cambiar…? (“Can we reschedule…?”). Days of the week take el (el martes = on Tuesday), and clock times use a las (a las cuatro = at four).",
    },
    vocab={
        "ru": (
            ("cambiar la reunión", "перенести встречу"),
            ("tengo cita con el médico", "у меня приём у врача"),
            ("¿Te viene bien…?", "Тебе удобно…?"),
            ("el miércoles a las cuatro", "в среду в четыре"),
            ("porque", "потому что"),
        ),
        "pl": (
            ("cambiar la reunión", "przełożyć spotkanie"),
            ("tengo cita con el médico", "mam wizytę u lekarza"),
            ("¿Te viene bien…?", "Czy pasuje ci…?"),
            ("el miércoles a las cuatro", "w środę o czwartej"),
            ("porque", "ponieważ / bo"),
        ),
        "en": (
            ("cambiar la reunión", "reschedule the meeting"),
            ("tengo cita con el médico", "I have a doctor’s appointment"),
            ("¿Te viene bien…?", "Does … work for you?"),
            ("el miércoles a las cuatro", "on Wednesday at four"),
            ("porque", "because"),
        ),
    },
)

ORDER = Mission(
    "a2-order-mixup", "spanish-a2-order-mixup",
    ("Disculpe, pedí una sopa y me trajo una ensalada.", "Lo siento. Ahora le traigo la sopa."),
    (("Una sopa.", "Un vaso de agua.", "Una ensalada."),
     ("Trae la cuenta.", "Trae el plato que pidió el cliente.", "Cambia la mesa del cliente.")),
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
    correct_answers=("2", "1"),
    grammar_note={
        "ru": "При вежливом обращении на «вы» (usted) глагол стоит в 3-м лице: disculpe (извините), me trajo (вы мне принесли), le traigo (принесу вам). Прошедшее время indefinido (pedí, trajo) передаёт завершённый факт, а ¿Podría…? смягчает просьбу.",
        "pl": "W uprzejmej formie „pan/pani” (usted) używamy form 3. osoby: disculpe (przepraszam), me trajo (podał/podała mi pan/pani), le traigo (przyniosę panu/pani). Czas przeszły indefinido (pedí, trajo) opisuje zakończone zdarzenie, a ¿Podría…? łagodzi prośbę.",
        "en": "Formal address (usted) uses 3rd-person verb forms: disculpe (excuse me), me trajo (you brought me), le traigo (I’ll bring you). The preterite tense (pedí, trajo) describes completed actions, and ¿Podría…? softens a request.",
    },
    vocab={
        "ru": (
            ("Disculpe,", "Извините (вежливо),"),
            ("pedí…", "я заказал(а)…"),
            ("me trajo…", "вы мне принесли…"),
            ("Lo siento.", "Мне жаль / Извините."),
            ("¿Podría cambiarlo, por favor?", "Не могли бы вы заменить это?"),
        ),
        "pl": (
            ("Disculpe,", "Przepraszam (uprzejmie),"),
            ("pedí…", "zamówiłem / zamówiłam…"),
            ("me trajo…", "podał(a) mi pan/pani…"),
            ("Lo siento.", "Przepraszam / Przykro mi."),
            ("¿Podría cambiarlo, por favor?", "Czy mógłby pan / mogłaby pani to wymienić?"),
        ),
        "en": (
            ("Disculpe,", "Excuse me (formal),"),
            ("pedí…", "I ordered…"),
            ("me trajo…", "you brought me…"),
            ("Lo siento.", "I’m sorry."),
            ("¿Podría cambiarlo, por favor?", "Could you please replace it?"),
        ),
    },
)

YESTERDAY = Mission(
    "a2-yesterday", "spanish-a2-yesterday",
    ("Ayer perdí el autobús y llegué tarde al trabajo.", "¿Y qué hiciste después?"),
    (("Perdió el autobús.", "Salió tarde del trabajo.", "Perdió las llaves en casa."),
     ("Primero perdí el autobús.", "Ayer llegué tarde al trabajo.", "Después hablé con mi jefe.")),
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
    correct_answers=("0", "2"),
    grammar_note={
        "ru": "Для последовательности завершённых действий в прошлом используется pretérito indefinido: perdí (пропустил/потерял), llegué (пришёл), hablé (поговорил), encontré (нашёл). Связки primero, después и al final выстраивают порядок событий.",
        "pl": "Do kolejnych zakończonych zdarzeń w przeszłości służy pretérito indefinido: perdí (nie zdążyłem / zgubiłem), llegué (dotarłem), hablé (porozmawiałem), encontré (znalazłem). Łączniki primero, después i al final porządkują historię.",
        "en": "Use the preterite tense (pretérito indefinido) for a sequence of completed past events: perdí (I missed/lost), llegué (I arrived), hablé (I spoke), encontré (I found). Connectors primero, después, and al final keep the order clear.",
    },
    vocab={
        "ru": (
            ("ayer", "вчера"),
            ("perdí el autobús", "я пропустил(а) автобус"),
            ("llegué tarde", "я опоздал(а)"),
            ("¿Y qué hiciste después?", "И что ты сделал(а) потом?"),
            ("al final", "в итоге / в конце концов"),
        ),
        "pl": (
            ("ayer", "wczoraj"),
            ("perdí el autobús", "nie zdążyłem / nie zdążyłam na autobus"),
            ("llegué tarde", "spóźniłem / spóźniłam się"),
            ("¿Y qué hiciste después?", "I co zrobiłeś / zrobiłaś później?"),
            ("al final", "w końcu / ostatecznie"),
        ),
        "en": (
            ("ayer", "yesterday"),
            ("perdí el autobús", "I missed the bus"),
            ("llegué tarde", "I arrived late"),
            ("¿Y qué hiciste después?", "And what did you do next?"),
            ("al final", "in the end"),
        ),
    },
)

PHARMACY = Mission(
    "a2-pharmacy", "spanish-a2-pharmacy",
    ("Buenos días. Desde ayer me duele la garganta y tengo un poco de fiebre.",
     "Tome una pastilla cada ocho horas y beba mucha agua."),
    (("Le duele la cabeza desde esta mañana.", "Tiene tos, pero no tiene fiebre.", "Le duele la garganta y tiene un poco de fiebre."),
     ("Una pastilla cada ocho horas.", "Dos pastillas antes de dormir.", "Una pastilla cada cuatro horas.")),
    "Buenos días. Desde ayer me duele la cabeza y tengo tos. ¿Qué me recomienda tomar?",
    "Tome una pastilla cada ocho horas.",
    {
        "ru": ("В аптеке", "Опиши лёгкие симптомы и пойми совет по приёму лекарства.",
               "Покупатель пришёл в аптеку с простудой. Обрати внимание на симптомы и дозировку.",
               "На что жалуется покупатель?", "Как нужно принимать лекарство?",
               "Me duele la garganta значит «у меня болит горло», а cada ocho horas — «каждые восемь часов».",
               "Подсказка: во второй реплике фармацевт называет одну таблетку и интервал в восемь часов.",
               "Со вчерашнего дня у тебя болит голова и есть кашель. Напиши 2–3 связанные фразы: поздоровайся, опиши симптомы и спроси, что можно принять.",
               "", "Теперь ты можешь объяснить симптомы в аптеке и понять дозировку.",
               "Как звучит совет: «Принимайте по одной таблетке каждые восемь часов»?"),
        "pl": ("W aptece", "Opisz łagodne objawy i zrozum zalecenie dawkowania.",
               "Klient przyszedł do apteki z przeziębieniem. Zwróć uwagę na objawy i dawkowanie.",
               "Na jakie objawy skarży się klient?", "Jak należy przyjmować lek?",
               "Me duele la garganta oznacza „boli mnie gardło”, a cada ocho horas to „co osiem godzin”.",
               "Podpowiedź: w drugiej wypowiedzi farmaceuta mówi o jednej tabletce i odstępie ośmiu godzin.",
               "Od wczoraj boli cię głowa i masz kaszel. Napisz 2–3 powiązane zdania: przywitaj się, opisz objawy i zapytaj, co warto wziąć.",
               "", "Potrafisz teraz opisać objawy w aptece i zrozumieć dawkowanie.",
               "Jak brzmi zalecenie: „Proszę brać jedną tabletkę co osiem godzin”?"),
        "en": ("At the pharmacy", "Explain mild symptoms and understand dosage advice.",
               "A customer visits a pharmacy with a cold. Listen for the symptoms and the dosage.",
               "What symptoms does the customer have?", "How should the customer take the medicine?",
               "Me duele la garganta means “my throat hurts”, and cada ocho horas means “every eight hours”.",
               "Hint: in the second line the pharmacist specifies one tablet and an eight-hour interval.",
               "You have had a headache and a cough since yesterday. Write 2–3 connected sentences: greet the pharmacist, describe your symptoms and ask what they recommend.",
               "", "You can now describe symptoms at a pharmacy and follow dosage advice.",
               "How do you say “Take one tablet every eight hours”?"),
    },
    level="A2",
    checklist={
        "ru": ("Есть приветствие или вежливое обращение.", "Описаны симптомы с me duele и tengo.", "Есть вопрос о рекомендации или лекарстве."),
        "pl": ("Jest powitanie lub uprzejmy zwrot.", "Objawy są opisane z me duele i tengo.", "Jest pytanie o polecany lek."),
        "en": ("You opened with a greeting.", "You described symptoms with me duele and tengo.", "You asked for a recommendation."),
    },
    correct_answers=("2", "0"),
    grammar_note={
        "ru": "Глагол doler работает как gustar: с единственным числом — me duele la garganta / la cabeza, с множественным — me duelen los oídos. В рекомендациях на «вы» (usted) используются формы повелительного наклонения: tome (принимайте), beba (пейте).",
        "pl": "Czasownik doler działa jak gustar: w liczbie pojedynczej — me duele la garganta / la cabeza, a w mnogiej — me duelen los oídos. W zaleceniach w formie „pan/pani” (usted) pojawia się tryb rozkazujący: tome (proszę brać), beba (proszę pić).",
        "en": "The verb doler works like gustar: use me duele for a singular body part (me duele la garganta) and me duelen for plural. Formal usted advice uses imperative forms: tome (take), beba (drink).",
    },
    vocab={
        "ru": (
            ("me duele la garganta", "у меня болит горло"),
            ("tengo fiebre / tos", "у меня температура / кашель"),
            ("una pastilla", "таблетка"),
            ("cada ocho horas", "каждые восемь часов"),
            ("¿Qué me recomienda?", "Что вы мне посоветуете?"),
        ),
        "pl": (
            ("me duele la garganta", "boli mnie gardło"),
            ("tengo fiebre / tos", "mam gorączkę / kaszel"),
            ("una pastilla", "tabletka"),
            ("cada ocho horas", "co osiem godzin"),
            ("¿Qué me recomienda?", "Co pan/pani poleca?"),
        ),
        "en": (
            ("me duele la garganta", "my throat hurts"),
            ("tengo fiebre / tos", "I have a fever / cough"),
            ("una pastilla", "a tablet / pill"),
            ("cada ocho horas", "every eight hours"),
            ("¿Qué me recomienda?", "What do you recommend?"),
        ),
    },
)

WEEKEND_PLANS = Mission(
    "a2-weekend-plans", "spanish-a2-weekend-plans",
    ("¿Qué planes tienes para el sábado? ¿Vamos a la montaña?",
     "Me encantaría, pero va a llover. Si llueve, podemos ir al cine."),
    (("Porque va a llover el sábado.", "Porque tiene que trabajar el sábado.", "Porque prefiere quedarse en casa."),
     ("Ir a la playa el domingo.", "Quedarse en casa a cocinar.", "Ir al cine si llueve.")),
    "El sábado por la mañana no puedo porque tengo clase. Si te viene bien, podemos cenar juntos por la tarde.",
    "Si llueve, podemos ir al cine.",
    {
        "ru": ("Планы на выходные", "Обсуди планы на выходные, предложи запасной вариант и договорись.",
               "Друзья обсуждают субботу, но погода может испортиться. Посмотри, как они находят запасной план.",
               "Почему второй собеседник сомневается насчёт поездки в горы?", "Какой запасной вариант он предлагает?",
               "Va a llover значит «будет дождь», а условие с si вводит запасной план: Si llueve, podemos…",
               "Подсказка: во второй реплике названо конкретное место, куда можно пойти вместо гор.",
               "В субботу утром ты занят(а) из-за занятий, но свободен(на) вечером. Напиши 2–3 связанные фразы: объясни причину и предложи альтернативный план на выходные.",
               "", "Теперь ты можешь обсудить планы на выходные и предложить альтернативу.",
               "Как сказать: «Если пойдёт дождь, мы можем пойти в кино»?"),
        "pl": ("Plany na weekend", "Omów plany na weekend, zaproponuj alternatywę i ustal spotkanie.",
               "Znajomi planują sobotę, ale pogoda może się popsuć. Zobacz, jak ustalają plan awaryjny.",
               "Dlaczego druga osoba waha się przed wyjazdem w góry?", "Jaki plan zapasowy proponuje?",
               "Va a llover oznacza „będzie padać”, a zdanie z si wprowadza plan zapasowy: Si llueve, podemos…",
               "Podpowiedź: w drugiej wypowiedzi pada konkretne miejsce zamiast gór.",
               "W sobotę rano masz zajęcia, ale wieczorem masz czas. Napisz 2–3 powiązane zdania: wyjaśnij przeszkodę i zaproponuj inny plan na weekend.",
               "", "Potrafisz teraz omówić plany na weekend i zaproponować alternatywę.",
               "Jak powiedzieć: „Jeśli będzie padać, możemy pójść do kina”?"),
        "en": ("Weekend plans", "Discuss weekend plans, suggest an alternative and agree on a plan.",
               "Two friends are planning Saturday, but the weather might get in the way. See how they agree on a backup plan.",
               "Why does the second speaker hesitate about going to the mountains?", "What backup plan is suggested?",
               "Va a llover means “it's going to rain”, and si introduces a backup plan: Si llueve, podemos…",
               "Hint: the second speaker names a specific indoor place to go instead of the mountains.",
               "You are busy on Saturday morning because of a class, but free in the evening. Write 2–3 connected sentences explaining the clash and suggesting an alternative weekend plan.",
               "", "You can now discuss weekend plans and suggest an alternative.",
               "How do you say “If it rains, we can go to the cinema”?"),
    },
    level="A2",
    checklist={
        "ru": ("Указано, когда ты не можешь и почему.", "Предложен альтернативный план с podemos или vamos.", "Есть условие или привязка ко времени (si, por la tarde)."),
        "pl": ("Wiadomo, kiedy nie możesz i dlaczego.", "Proponujesz alternatywę z podemos lub vamos.", "Jest warunek albo konkretna pora (si, por la tarde)."),
        "en": ("You said when you can't make it and why.", "You suggested an alternative with podemos or vamos.", "You included a condition or time (si, por la tarde)."),
    },
    correct_answers=("0", "2"),
    grammar_note={
        "ru": "Для реального условия в настоящем или будущем используется si + настоящее время (Si llueve, podemos ir… — «Если пойдёт дождь, мы можем пойти…»). Конструкция ir a + инфинитив (va a llover) описывает ближайшие планы и прогноз, а me encantaría вежливо выражает желание.",
        "pl": "Dla realnego warunku w teraźniejszości lub przyszłości używamy si + czas teraźniejszy (Si llueve, podemos ir… — „Jeśli będzie padać, możemy pójść…”). Konstrukcja ir a + bezokolicznik (va a llover) wyraża bliskie plany i prognozę, a me encantaría uprzejmie oznacza „bardzo chętnie”.",
        "en": "Use si + present tense for real conditions (Si llueve, podemos ir… = “If it rains, we can go…”). Ir a + infinitive (va a llover) expresses near-future plans or forecasts, and me encantaría politely means “I would love to”.",
    },
    vocab={
        "ru": (
            ("¿Qué planes tienes…?", "Какие у тебя планы…?"),
            ("Me encantaría, pero…", "С удовольствием, но…"),
            ("va a llover", "пойдёт дождь"),
            ("si llueve", "если пойдёт дождь"),
            ("podemos ir al cine", "мы можем пойти в кино"),
        ),
        "pl": (
            ("¿Qué planes tienes…?", "Jakie masz plany…?"),
            ("Me encantaría, pero…", "Bardzo chętnie, ale…"),
            ("va a llover", "będzie padać"),
            ("si llueve", "jeśli będzie padać"),
            ("podemos ir al cine", "możemy pójść do kina"),
        ),
        "en": (
            ("¿Qué planes tienes…?", "What plans do you have…?"),
            ("Me encantaría, pero…", "I’d love to, but…"),
            ("va a llover", "it’s going to rain"),
            ("si llueve", "if it rains"),
            ("podemos ir al cine", "we can go to the cinema"),
        ),
    },
)

HOTEL = Mission(
    "a2-hotel-luggage", "spanish-a2-hotel-luggage",
    ("Buenos días, tengo una reserva a nombre de García. ¿Ya puedo entrar en la habitación?",
     "La habitación estará lista a las tres, pero puede dejar el equipaje aquí."),
    (("A las dos.", "A las cuatro.", "A las tres."),
     ("Dejar el equipaje en recepción.", "Subir ya a la habitación.", "Cambiar la reserva.")),
    "Buenos días, tengo una reserva a nombre de Pérez. ¿Puedo dejar la maleta aquí hasta que esté lista la habitación?",
    "¿Puedo dejar el equipaje aquí?",
    {
        "ru": ("Оставить багаж в отеле", "Назови бронь и попроси оставить багаж до заселения.",
               "Гость приехал в отель раньше времени заселения. Послушай, что предлагает администратор.",
               "Во сколько будет готов номер?", "Что гость может сделать до заселения?",
               "Подсказка: после estará lista администратор называет время.",
               "Подсказка: во второй реплике после pero есть решение для багажа.",
               "Ты приехал(а) раньше, а номер ещё не готов. Напиши 2–3 связанные фразы: представься как гость с бронью на имя Pérez и спроси, можно ли оставить чемодан до заселения.",
               "", "Теперь ты можешь назвать бронь и попросить оставить багаж.", "Как спросить: «Можно оставить багаж здесь?»"),
        "pl": ("Zostawienie bagażu w hotelu", "Podaj nazwisko z rezerwacji i poproś o przechowanie bagażu przed zameldowaniem.",
               "Gość przyjeżdża do hotelu przed porą zameldowania. Posłuchaj, co proponuje recepcjonista.",
               "O której pokój będzie gotowy?", "Co gość może zrobić przed zameldowaniem?",
               "Podpowiedź: po estará lista recepcjonista podaje godzinę.",
               "Podpowiedź: w drugiej wypowiedzi po pero pada propozycja dotycząca bagażu.",
               "Przyjeżdżasz wcześniej, a pokój nie jest jeszcze gotowy. Napisz 2–3 powiązane zdania: podaj nazwisko z rezerwacji (Pérez) i zapytaj, czy możesz zostawić walizkę do zameldowania.",
               "", "Potrafisz teraz podać nazwisko z rezerwacji i poprosić o przechowanie bagażu.", "Jak zapytać: „Czy mogę tu zostawić bagaż?”"),
        "en": ("Leaving luggage at a hotel", "Give the name on your booking and ask to leave your luggage before check-in.",
               "A guest arrives at the hotel before check-in. Listen to what the receptionist offers.",
               "What time will the room be ready?", "What can the guest do before check-in?",
               "Hint: the receptionist gives the time after estará lista.",
               "Hint: listen for the solution involving the luggage after pero.",
               "You arrive early and the room isn't ready. Write 2–3 connected sentences: say your booking is under Pérez and ask if you can leave your suitcase until check-in.",
               "", "You can now give the name on your booking and ask to leave your luggage.", "How do you ask “Can I leave the luggage here?”"),
    },
    level="A2",
    correct_answers=("2", "0"),
    checklist={
        "ru": ("Названа фамилия из брони: a nombre de Pérez.", "Есть вежливая просьба с ¿Puedo dejar…?", "Понятно, до какого момента нужно оставить чемодан."),
        "pl": ("Podajesz nazwisko z rezerwacji: a nombre de Pérez.", "Grzecznie pytasz: ¿Puedo dejar…?", "Wiadomo, do kiedy chcesz zostawić walizkę."),
        "en": ("You give the booking name with a nombre de Pérez.", "You ask politely with ¿Puedo dejar…?", "You make clear how long you want to leave the suitcase."),
    },
    grammar_note={
        "ru": "A nombre de вводит фамилию, на которую оформлена бронь. Для вежливой просьбы подойдёт ¿Puedo + инфинитив?, например ¿Puedo dejar la maleta aquí?",
        "pl": "A nombre de wprowadza nazwisko z rezerwacji. Aby grzecznie zapytać o pozwolenie, użyj ¿Puedo + bezokolicznik?, np. ¿Puedo dejar la maleta aquí?",
        "en": "A nombre de introduces the name on the booking. To ask politely for permission, use ¿Puedo + infinitive?, as in ¿Puedo dejar la maleta aquí?",
    },
    vocab={
        "ru": (("una reserva", "бронь"), ("a nombre de", "на имя"), ("la habitación", "номер"), ("el equipaje", "багаж"), ("la maleta", "чемодан")),
        "pl": (("una reserva", "rezerwacja"), ("a nombre de", "na nazwisko"), ("la habitación", "pokój"), ("el equipaje", "bagaż"), ("la maleta", "walizka")),
        "en": (("una reserva", "a booking"), ("a nombre de", "under the name of"), ("la habitación", "the room"), ("el equipaje", "the luggage"), ("la maleta", "the suitcase")),
    },
)


LESSONS = (
    CAFE, INTRODUCTIONS, DIRECTIONS, SHOPPING, TIME_TRANSPORT,
    MEETING, ORDER, YESTERDAY, PHARMACY, WEEKEND_PLANS, HOTEL,
)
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
    "shopping": {
        "ru": ("Посетитель говорит Quisiera una barra de pan: он хочет купить батон хлеба.",
               "¿Cuánto cuesta la fruta? спрашивает цену фруктов. ¿Cuánto cuesta…? пригодится для любой покупки."),
        "pl": ("Klient mówi Quisiera una barra de pan: prosi o bagietkę.",
               "¿Cuánto cuesta la fruta? pyta o cenę owoców. Zwrot ¿Cuánto cuesta…? przyda się przy każdych zakupach."),
        "en": ("The customer says Quisiera una barra de pan: they would like a loaf of bread.",
               "¿Cuánto cuesta la fruta? asks the price of the fruit. You can use ¿Cuánto cuesta…? for any purchase."),
    },
    "time-transport": {
        "ru": ("В ответе звучит Sale a las diez y media: поезд отправляется в 10:30. Y media значит «с половиной».",
               "Un billete de ida значит «билет в одну сторону». Для билета туда и обратно добавляют y vuelta."),
        "pl": ("W odpowiedzi pada Sale a las diez y media: pociąg odjeżdża o 10:30. Y media oznacza „i pół”.",
               "Un billete de ida znaczy „bilet w jedną stronę”. Na bilet powrotny dodaje się y vuelta."),
        "en": ("The reply is Sale a las diez y media: the train leaves at 10:30. Y media means “and a half”.",
               "Un billete de ida means “a one-way ticket”. Add y vuelta for a round-trip ticket."),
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
    "a2-pharmacy": {
        "ru": ("Me duele la garganta y tengo un poco de fiebre: у покупателя болит горло и есть небольшая температура.",
               "Tome una pastilla cada ocho horas значит «Принимайте по одной таблетке каждые восемь часов»."),
        "pl": ("Me duele la garganta y tengo un poco de fiebre: klienta boli gardło i ma lekką gorączkę.",
               "Tome una pastilla cada ocho horas znaczy „Proszę brać jedną tabletkę co osiem godzin”."),
        "en": ("Me duele la garganta y tengo un poco de fiebre: the customer has a sore throat and a mild fever.",
               "Tome una pastilla cada ocho horas means “Take one tablet every eight hours”."),
    },
    "a2-weekend-plans": {
        "ru": ("Va a llover значит «пойдёт дождь». Поэтому прогулка в горах под вопросом.",
               "Si llueve, podemos ir al cine значит «Если пойдёт дождь, мы можем пойти в кино». Это запасной план."),
        "pl": ("Va a llover znaczy „będzie padać”. Dlatego wyjazd w góry stoi pod znakiem zapytania.",
               "Si llueve, podemos ir al cine znaczy „Jeśli będzie padać, możemy pójść do kina”. To plan awaryjny."),
        "en": ("Va a llover means “it's going to rain”. That's why going to the mountains may not work.",
               "Si llueve, podemos ir al cine means “If it rains, we can go to the cinema”. That's the backup plan."),
    },
    "a2-hotel-luggage": {
        "ru": ("Estará lista a las tres значит «будет готова в три»; lista относится к слову habitación.",
               "Puede dejar el equipaje aquí значит «Можете оставить багаж здесь». Бронь менять не нужно."),
        "pl": ("Estará lista a las tres znaczy „będzie gotowy o trzeciej”; lista odnosi się do słowa habitación.",
               "Puede dejar el equipaje aquí oznacza „Może pan/pani zostawić tutaj bagaż”. Nie trzeba zmieniać rezerwacji."),
        "en": ("Estará lista a las tres means “it'll be ready at three”; lista describes the habitación.",
               "Puede dejar el equipaje aquí means “You can leave the luggage here”. There is no need to change the booking."),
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
        "saved_date": "Фраза сохранена для повторения:", "show_answer": "Показать ответ", "reviewed": "Повторил", "review_hard": "Было трудно", "review_recalled": "Вспомнил", "again": "Пройти ещё раз",
        "compare": "Сравнить с примером", "check": "Проверить ответ", "correct_label": "Верно.", "write_next": "Теперь составь свою фразу.",
        "audio": "Прослушать диалог", "audio_phrase": "Прослушать фразу", "audio_slow": "Медленнее", "audio_label": "Сначала послушай. Если нужно, открой текст диалога.",
        "transcript": "Текст диалога",
        "next_lesson": "Следующий урок", "resume_lesson": "Продолжить начатый урок", "to_practice": "К практике", "level_done": "Все уроки этого уровня пройдены",
        "audio_unavailable": "Не удалось воспроизвести запись. Попробуй ещё раз.",
        "guest": "Попробуй первый шаг без регистрации.", "guest_done": "Верно! После входа можно продолжить урок.",
        "guest_wrong": "Попробуй ещё раз. Послушай, что заказал посетитель, или открой текст диалога.",
        "register": "Создать аккаунт и продолжить", "login": "Войти", "lesson_title": "Испанский {level}",
        "placeholder": "Напиши по-испански", "sync_error": "Не удалось сохранить. Попробуй ещё раз.",
        "local_only": "Пока хранится в этом браузере.", "retry": "Попробуй ещё раз",
        "switch_to_spanish": "Переключиться на испанский",
        "empty_draft_notice": "Поле пока пустое. Напиши свой вариант выше или нажми ещё раз, чтобы закончить без ответа.",
        "finish_anyway": "Закончить без ответа",
        "reference": "Слова и грамматика",
        "grammar_heading": "Грамматика",
        "vocab_heading": "Ключевые выражения",
        "progress_summary": "Пройдено {completed} из {total} уроков",
        "public_demo_link": "Попробовать испанский · A1",
    },
    "pl": {
        "back": "Do lekcji", "continue_lesson": "Kontynuuj lekcję", "step_choice": "Krok 1 z 3 · Wybierz odpowiedź", "step_write": "Krok 2 z 3 · Napisz własną odpowiedź",
        "step_done": "Krok 3 z 3 · Podsumowanie", "finish": "Zakończ lekcję", "save_phrase": "Zapisz ten zwrot",
        "save_intro": "To osobny zwrot z lekcji. Nie zastępuje twojej odpowiedzi.",
        "privacy": "Samodzielna ocena: tekst nie jest wysyłany ani oceniany automatycznie. Szkic znika po zamknięciu karty.",
        "review_title": "Powtórka hiszpańskiego", "review_due": "Czas powtórzyć zwrot", "empty": "Nie masz jeszcze zapisanego zwrotu.",
        "saved_date": "Zwrot jest zapisany do powtórki:", "show_answer": "Pokaż odpowiedź", "reviewed": "Oznacz jako powtórzone", "review_hard": "Było trudno", "review_recalled": "Pamiętam", "again": "Przejdź ponownie",
        "compare": "Porównaj z przykładem", "check": "Sprawdź odpowiedź", "correct_label": "Dobrze.", "write_next": "Teraz ułóż własne zdanie.",
        "audio": "Odtwórz dialog", "audio_phrase": "Odtwórz zwrot", "audio_slow": "Wolniej", "audio_label": "Najpierw posłuchaj. W razie potrzeby otwórz tekst dialogu.",
        "transcript": "Tekst dialogu",
        "next_lesson": "Następna lekcja", "resume_lesson": "Wróć do rozpoczętej lekcji", "to_practice": "Do ćwiczeń", "level_done": "Wszystkie lekcje na tym poziomie są ukończone",
        "audio_unavailable": "Nie udało się odtworzyć nagrania. Spróbuj ponownie.",
        "guest": "Wypróbuj pierwszy krok bez rejestracji.", "guest_done": "Dobrze! Zaloguj się, by kontynuować lekcję.",
        "guest_wrong": "Spróbuj jeszcze raz. Posłuchaj, co zamówił klient, albo otwórz tekst dialogu.",
        "register": "Utwórz konto i kontynuuj", "login": "Zaloguj się", "lesson_title": "Hiszpański {level}",
        "placeholder": "Napisz po hiszpańsku", "sync_error": "Nie udało się zapisać. Spróbuj ponownie.",
        "local_only": "Na razie zapisano tylko w tej przeglądarce.", "retry": "Spróbuj ponownie",
        "switch_to_spanish": "Przełącz na hiszpański",
        "empty_draft_notice": "Pole jest jeszcze puste. Napisz własną odpowiedź powyżej lub kliknij ponownie, aby zakończyć bez odpowiedzi.",
        "finish_anyway": "Zakończ bez odpowiedzi",
        "reference": "Słownictwo i gramatyka",
        "grammar_heading": "Gramatyka",
        "vocab_heading": "Kluczowe zwroty",
        "progress_summary": "Ukończono {completed} z {total} lekcji",
        "public_demo_link": "Wypróbuj hiszpański · A1",
    },
    "en": {
        "back": "Back to lessons", "continue_lesson": "Continue lesson", "step_choice": "Step 1 of 3 · Choose an answer", "step_write": "Step 2 of 3 · Write your own answer",
        "step_done": "Step 3 of 3 · Summary", "finish": "Finish lesson", "save_phrase": "Save this phrase",
        "save_intro": "This is a separate phrase from the lesson. It does not replace your answer.",
        "privacy": "Self-check: your answer is not sent or graded automatically. The draft stays until you close this tab.",
        "review_title": "Spanish review", "review_due": "Time to review the phrase", "empty": "You haven't saved a phrase yet.",
        "saved_date": "The phrase is saved for Spanish review:", "show_answer": "Show answer", "reviewed": "Mark as reviewed", "review_hard": "It was hard", "review_recalled": "I remembered", "again": "Do the lesson again",
        "compare": "Compare with an example", "check": "Check answer", "correct_label": "Correct.", "write_next": "Now make up a phrase of your own.",
        "audio": "Play the dialogue", "audio_phrase": "Play the phrase", "audio_slow": "Slower", "audio_label": "Listen first. Open the transcript if you need it.",
        "transcript": "Dialogue transcript",
        "next_lesson": "Next lesson", "resume_lesson": "Resume lesson", "to_practice": "Go to Practice", "level_done": "You’ve finished all lessons at this level",
        "audio_unavailable": "Could not play the recording. Try again.",
        "guest": "Try the first step without signing up.", "guest_done": "Correct! Sign in to continue the lesson.",
        "guest_wrong": "Try again. Listen to the customer’s order, or open the transcript.",
        "register": "Create an account and continue", "login": "Sign in", "lesson_title": "Spanish {level}",
        "placeholder": "Write in Spanish", "sync_error": "Could not save. Try again.",
        "local_only": "For now this is saved in this browser.", "retry": "Try again",
        "switch_to_spanish": "Switch to Spanish",
        "empty_draft_notice": "The box is still empty. Write your answer above, or click again to finish without writing.",
        "finish_anyway": "Finish without writing",
        "reference": "Vocabulary & grammar",
        "grammar_heading": "Grammar",
        "vocab_heading": "Key expressions",
        "progress_summary": "{completed} of {total} lessons completed",
        "public_demo_link": "Try Spanish · A1",
    },
}


def progress_summary(completed: int, total: int) -> str:
    language = interface_language()
    template = UI.get(language, UI["ru"])["progress_summary"]
    return template.format(completed=completed, total=total)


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
