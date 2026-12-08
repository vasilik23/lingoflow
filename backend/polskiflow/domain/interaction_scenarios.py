"""Static, reviewable scenarios for interaction and mediation practice."""

from dataclasses import dataclass
from types import SimpleNamespace
from polskiflow.domain.b1_training_speaking import training_speaking_tasks


@dataclass(frozen=True)
class ScenarioOption:
    id: str
    text: str


@dataclass(frozen=True)
class InteractionScenario:
    id: str
    level: str
    mode: str
    title: str
    situation: str
    prompt: str
    options: tuple[ScenarioOption, ...]
    correct_option_id: str
    explanation: str


@dataclass(frozen=True)
class SequenceBlock:
    id: str
    text: str


@dataclass(frozen=True)
class SequenceScenario:
    id: str
    level: str
    mode: str
    title: str
    situation: str
    prompt: str
    blocks: tuple[SequenceBlock, ...]
    correct_order: tuple[str, ...]
    explanation: str


@dataclass(frozen=True)
class FreeProductionScenario:
    id: str
    level: str
    mode: str
    title: str
    situation: str
    task: str
    checklist: tuple[str, ...]


@dataclass(frozen=True)
class SpeakingScenario:
    id: str
    level: str
    title: str
    situation: str
    task: str
    preparation_seconds: int
    response_seconds: int
    outline: tuple[str, ...]
    checklist: tuple[str, ...]
    sample_answer: str
    image: str = ""
    image_alt: str = ""
    image_description: str = ""
    dialogue_turns: tuple[str, ...] = ()


SCENARIOS = (
    InteractionScenario(
        id="a1-greeting-intro",
        level="A1",
        mode="Взаимодействие",
        title="Познакомиться в новой группе",
        situation="На первом занятии преподаватель говорит: «Dzień dobry! Jak się nazywasz i skąd jesteś?».",
        prompt="Какой ответ звучит естественно и вежливо?",
        options=(
            ScenarioOption("a", "Dzień dobry! Mam na imię Kasia i jestem z Ukrainy."),
            ScenarioOption("b", "Cześć, ty! Nazywa się Kasia."),
            ScenarioOption("c", "Do widzenia, dziękuję bardzo."),
        ),
        correct_option_id="a",
        explanation="Ответ подходит по регистру («Dzień dobry!») и отвечает на оба вопроса: называет имя («Mam na imię…») и откуда ты («jestem z…»).",
    ),
    InteractionScenario(
        id="a2-reschedule-meeting",
        level="A2",
        mode="Взаимодействие",
        title="Перенести встречу на другой день",
        situation="Ты договорился встретиться с коллегой во вторник в 17:00, но у тебя запись к врачу. Нужно вежливо перенести встречу.",
        prompt="Какой ответ сразу помогает договориться о новом времени?",
        options=(
            ScenarioOption("a", "We wtorek nie mogę, bo mam wizytę u lekarza. Czy możemy przełożyć spotkanie na środę o osiemnastej?"),
            ScenarioOption("b", "Nie przyjdę we wtorek."),
            ScenarioOption("c", "Wtorek jest bardzo zły, wybierz coś sam."),
        ),
        correct_option_id="a",
        explanation="Хороший ответ кратко объясняет причину и сразу предлагает конкретный альтернативный день и время.",
    ),
    InteractionScenario(
        id="weekend-plan",
        level="B1",
        mode="Взаимодействие",
        title="Договориться о плане",
        situation="Вы с другом выбираете: поехать в субботу за город или остаться в городе. Друг предпочитает город, а ты — поездку.",
        prompt="Как поддержать разговор и приблизиться к общему решению?",
        options=(
            ScenarioOption("a", "Jedziemy za miasto. Nie ma o czym rozmawiać."),
            ScenarioOption("b", "Rozumiem, że wolisz zostać w mieście. Może pojedziemy rano za miasto, a wieczorem wrócimy na koncert?"),
            ScenarioOption("c", "Skoro nie chcesz jechać, sam wszystko zaplanuj."),
        ),
        correct_option_id="b",
        explanation="Ответ признаёт предпочтение собеседника и предлагает конкретный компромисс. Остальные варианты закрывают обсуждение или перекладывают решение.",
    ),
    InteractionScenario(
        id="meeting-position",
        level="B2",
        mode="Медиация",
        title="Нейтрально передать позицию",
        situation="На встрече Анна говорит: «Ten termin jest absurdalny, nikt nie zdąży». Нужно кратко передать её позицию руководителю.",
        prompt="Какая формулировка сохраняет смысл без лишней эмоциональности?",
        options=(
            ScenarioOption("a", "Anna uważa, że zaproponowany termin może być zbyt krótki, aby zespół zakończył pracę."),
            ScenarioOption("b", "Anna powiedziała, że kierownik wyznacza absurdalne terminy."),
            ScenarioOption("c", "Anna nie chce pracować nad tym zadaniem."),
        ),
        correct_option_id="a",
        explanation="Нейтральная версия сохраняет главное опасение — недостаток времени — но не приписывает Анне критику человека или отказ от работы.",
    ),
    InteractionScenario(
        id="clinic-message",
        level="B1",
        mode="Медиация",
        title="Объяснить информацию проще",
        situation="В сообщении клиники написано: «Pacjenci są zobowiązani stawić się na czczo». Знакомый пока слабо читает по-польски.",
        prompt="Как просто и точно объяснить сообщение?",
        options=(
            ScenarioOption("a", "Musisz przyjść wcześniej niż zwykle."),
            ScenarioOption("b", "Przed wizytą nie jedz ani nie pij tego, czego zabroniła klinika; sprawdź też jej dokładne zalecenia."),
            ScenarioOption("c", "Wizyta została odwołana."),
        ),
        correct_option_id="b",
        explanation="Ответ объясняет выражение «na czczo» простыми словами и предлагает сверить точные медицинские указания, не добавляя неподтверждённых деталей.",
    ),
    InteractionScenario(
        id="formal-reply",
        level="B2",
        mode="Взаимодействие",
        title="Выбрать подходящий регистр",
        situation="Преподаватель официально просит прислать исправленную работу до пятницы. Нужно ответить по электронной почте.",
        prompt="Какой ответ соответствует ситуации?",
        options=(
            ScenarioOption("a", "Spoko, ogarnę to."),
            ScenarioOption("b", "Szanowna Pani, dziękuję za wiadomość. Prześlę poprawioną pracę do piątku. Z poważaniem, Marta Nowak"),
            ScenarioOption("c", "Praca będzie, kiedy będzie gotowa."),
        ),
        correct_option_id="b",
        explanation="Вариант подтверждает срок и использует уместные приветствие и завершение. Остальные ответы слишком разговорные или резкие для официальной переписки.",
    ),
    InteractionScenario(
        id="community-summary",
        level="B2",
        mode="Медиация",
        title="Свести две позиции",
        situation="Жители хотят больше деревьев на площади, а владельцы магазинов боятся потерять парковочные места. Ты подводишь итог обсуждения.",
        prompt="Как обозначить обе позиции и следующий шаг?",
        options=(
            ScenarioOption("a", "Mieszkańcy mają rację, więc parking trzeba usunąć."),
            ScenarioOption("b", "Jedni chcą więcej zieleni, drudzy potrzebują dostępu dla klientów. Sprawdźmy wariant z drzewami i krótkim postojem przy sklepach."),
            ScenarioOption("c", "Nie da się pogodzić tych oczekiwań."),
        ),
        correct_option_id="b",
        explanation="Ответ видимо представляет обе стороны и предлагает проверяемый компромисс, не объявляя одну позицию единственно правильной.",
    ),
)


SCENARIOS_BY_ID = {scenario.id: scenario for scenario in SCENARIOS}


SEQUENCE_SCENARIOS = (
    SequenceScenario(
        id="a1-cafe-order",
        level="A1",
        mode="Взаимодействие",
        title="Сделать простой заказ в кафе",
        situation="Ты подходишь к кассе в кофейне и хочешь заказать кофе с молоком, а затем вежливо поблагодарить.",
        prompt="Расставь фразы в естественном порядке диалога.",
        blocks=(
            SequenceBlock("thanks", "Dziękuję bardzo, płacę kartą."),
            SequenceBlock("greeting", "Dzień dobry!"),
            SequenceBlock("order", "Poproszę dużą kawę z mlekiem i szklankę wody."),
        ),
        correct_order=("greeting", "order", "thanks"),
        explanation="Естественный порядок в польском кафе: приветствие, конкретный заказ с «Poproszę» и благодарность с указанием способа оплаты.",
    ),
    SequenceScenario(
        id="a2-shop-return",
        level="A2",
        mode="Взаимодействие",
        title="Обменять покупку в магазине",
        situation="Вчера ты купил свитер, но дома понял, что размер слишком маленький. У тебя есть чек, и ты хочешь обменять его на размер больше.",
        prompt="Собери понятное обращение к продавцу.",
        blocks=(
            SequenceBlock("request", "Czy mogę wymienić ten sweter na większy rozmiar?"),
            SequenceBlock("receipt", "Dzień dobry, kupiłem wczoraj ten sweter i mam paragon."),
            SequenceBlock("problem", "Niestety w domu okazało się, że jest za mały."),
        ),
        correct_order=("receipt", "problem", "request"),
        explanation="Сначала показываем контекст и чек, затем объясняем проблему с размером и формулируем вежливую просьбу об обмене.",
    ),
    SequenceScenario(
        id="library-request",
        level="B1",
        mode="Взаимодействие",
        title="Собрать вежливую просьбу",
        situation="В библиотеке нужная книга выдана. Ты хочешь узнать о возврате и попросить забронировать её.",
        prompt="Расставь смысловые блоки в естественном порядке.",
        blocks=(
            SequenceBlock("request", "Czy mogłaby pani zarezerwować ją dla mnie?"),
            SequenceBlock("context", "Widzę, że książka jest teraz wypożyczona."),
            SequenceBlock("question", "Czy wiadomo, kiedy zostanie zwrócona?"),
        ),
        correct_order=("context", "question", "request"),
        explanation="Сначала обозначаем общую ситуацию, затем уточняем факт и только после этого формулируем просьбу. Так сотруднику понятно, к чему относится бронирование.",
    ),
    SequenceScenario(
        id="delay-mediation",
        level="B2",
        mode="Медиация",
        title="Передать сообщение о задержке",
        situation="Коллега не видел письма: поставщик задерживает доставку на два дня, поэтому монтаж начнётся позже, но итоговый срок пока не меняется.",
        prompt="Собери нейтральное и логичное резюме.",
        blocks=(
            SequenceBlock("effect", "W rezultacie montaż zacznie się później."),
            SequenceBlock("reservation", "Na razie nie zmienia to jednak końcowego terminu projektu."),
            SequenceBlock("cause", "Dostawca poinformował o dwudniowym opóźnieniu dostawy."),
        ),
        correct_order=("cause", "effect", "reservation"),
        explanation="Последовательность «причина → последствие → важная оговорка» передаёт все факты и не создаёт ложного впечатления, что конечный срок уже перенесён.",
    ),
    SequenceScenario(
        id="neighbour-compromise",
        level="B2",
        mode="Взаимодействие",
        title="Предложить соседям компромисс",
        situation="Одни жильцы хотят тишины во дворе, другие просят оставить место для вечерних встреч.",
        prompt="Выстрой ответ, который ведёт к проверяемому решению.",
        blocks=(
            SequenceBlock("proposal", "Możemy wyznaczyć miejsce spotkań i ustalić ciszę po godzinie 21."),
            SequenceBlock("check", "Po miesiącu sprawdźmy, czy takie rozwiązanie działa dla obu stron."),
            SequenceBlock("positions", "Jedni potrzebują spokojnego odpoczynku, a drudzy miejsca do spotkań."),
        ),
        correct_order=("positions", "proposal", "check"),
        explanation="Ответ сначала признаёт обе потребности, затем предлагает конкретное правило и срок проверки. Компромисс можно оценить и при необходимости изменить.",
    ),
)


SEQUENCE_SCENARIOS_BY_ID = {
    scenario.id: scenario for scenario in SEQUENCE_SCENARIOS
}


FREE_PRODUCTION_SCENARIOS = (
    FreeProductionScenario(
        id="schedule-compromise",
        level="B1",
        mode="Взаимодействие",
        title="Предложить компромисс в переписке",
        situation="Друг хочет встретиться в пятницу вечером, но ты можешь только в субботу до обеда.",
        task="Напиши по-польски короткий ответ: признай предложение, объясни ограничение и предложи конкретную альтернативу.",
        checklist=(
            "Я отреагировал на предложение собеседника, а не начал новую тему.",
            "Я кратко и вежливо объяснил своё ограничение.",
            "Я предложил конкретное время или попросил выбрать из вариантов.",
        ),
    ),
    FreeProductionScenario(
        id="event-mediation",
        level="B2",
        mode="Медиация",
        title="Передать важное из объявления",
        situation="Организатор сообщил: встреча переносится с 18:00 на 19:30 из-за задержки поезда; место не меняется, регистрацию продлили до 19:15.",
        task="Передай по-польски эту информацию знакомому нейтрально и понятно, не копируя исходную формулировку.",
        checklist=(
            "Я сохранил причину переноса, новое время и прежнее место.",
            "Я упомянул новый срок регистрации и не добавил своих догадок.",
            "Текст понятен человеку, который не видел исходного объявления.",
        ),
    ),
    FreeProductionScenario(
        id="c1-policy-mediation",
        level="C1",
        mode="Медиация · C1",
        title="Синтез двух позиций на консультации",
        situation="Жители района и владельцы малого бизнеса спорят об ограничении въезда автомобилей в центр. Нужно подготовить нейтральное резюме для протокола.",
        task="Напиши 6–8 предложений по-польски: сформулируй суть обеих позиций без оценочных ярлыков, выдели общую цель и предложи условие пилотного решения.",
        checklist=(
            "Я точно передал аргументы обеих сторон без искажения.",
            "Я выделил точку согласия, на которую можно опереться.",
            "Пилотное условие сформулировано конкретно и проверяемо.",
            "Регистр выдержан как нейтральный протокольный.",
        ),
    ),
    FreeProductionScenario(
        id="c2-executive-reframing",
        level="C2",
        mode="Медиация · C2",
        title="Переформулировка экспертных рисков для широкой аудитории",
        situation="Технический аудит выявил три ограничения в городском цифровом сервисе. Нужно объяснить их гражданам честно, но без паники и канцеляризмов.",
        task="Напиши 7–9 предложений по-польски: передай суть ограничений, обозначь границы ответственности и конкретные шаги по устранению в выверенном публичном регистре.",
        checklist=(
            "Ни одно существенное техническое ограничение не скрыто и не приукрашено.",
            "Формулировки ясны неспециалисту и лишены канцелярских штампов.",
            "Границы ответственности и сроки обозначены однозначно.",
            "Тон остаётся спокойным, точным и уважительным.",
        ),
    ),
)


SPEAKING_SCENARIOS = (
    SpeakingScenario(
        id="a1-asking-directions",
        level="A1",
        title="Pytanie o drogę",
        situation="Jesteś w centrum miasta i szukasz dworca głównego albo przystanku autobusowego.",
        task="Przywitaj się uprzejmie, zapytaj przechodnia o drogę na dworzec, dopytaj, czy to daleko, i podziękuj.",
        preparation_seconds=45,
        response_seconds=90,
        outline=("вежливо обратись к прохожему", "спроси, где находится вокзал", "уточни, далеко ли это, и поблагодари"),
        checklist=(
            "Я начал с вежливого «Przepraszam» или «Dzień dobry».",
            "Я ясно спросил дорогу («Gdzie jest…? / Jak dojść do…?»).",
            "Я уточнил расстояние или направление и поблагодарил.",
        ),
        sample_answer=(
            "Przepraszam, dzień dobry! Czy może mi pan powiedzieć, gdzie jest dworzec główny? "
            "Czy to daleko stąd, czy mogę iść prosto? Bardzo dziękuję za pomoc, miłego dnia!"
        ),
    ),
    SpeakingScenario(
        id="a2-doctor-appointment",
        level="A2",
        title="Wizyta u lekarza",
        situation="Od dwóch dni źle się czujesz i dzwonisz albo przychodzisz do przychodni, żeby umówić wizytę i opisać objawy.",
        task="Przywitaj się, powiedz, jakie masz objawy, od kiedy się utrzymują, i zapytaj o wolny termin u lekarza.",
        preparation_seconds=45,
        response_seconds=120,
        outline=("поприветствуй и объясни цель обращения", "назови 2–3 симптома и как давно они начались", "попроси записать и уточни свободное время"),
        checklist=(
            "Я вежливо поприветствовал сотрудника клиники.",
            "Я назвал конкретные симптомы и указал, сколько дней они длятся.",
            "Я попросил записаться и уточнил удобное время приёма.",
        ),
        sample_answer=(
            "Dzień dobry! Chciałbym umówić się na wizytę do lekarza rodzinnego. Od dwóch dni boli mnie gardło, "
            "mam katar i lekką gorączkę. Czy jest wolny termin dzisiaj po południu albo jutro rano? Dziękuję za pomoc."
        ),
    ),
    SpeakingScenario(
        id="neighbourhood-change",
        level="B1",
        title="Zmiana w twojej okolicy",
        situation="W twojej okolicy otwarto nowe miejsce, które wpłynęło na życie mieszkańców.",
        task="Opowiedz, co się zmieniło, podaj dwie korzyści albo trudności i wyraź swoją opinię.",
        preparation_seconds=45,
        response_seconds=180,
        outline=("назови место и изменение", "приведи два конкретных последствия", "заверши своим мнением"),
        checklist=(
            "Я выполнил все три пункта задания, а не только описал место.",
            "Ответ имеет понятное начало, развитие и завершение.",
            "Я использовал связки и не повторял постоянно одни слова.",
            "Я заметил ошибки в формах, но они не разрушили смысл.",
            "Речь в основном понятна без чтения текста перед глазами.",
        ),
        sample_answer=(
            "Niedawno w mojej okolicy otwarto małą bibliotekę z kawiarnią. Wcześniej brakowało nam spokojnego "
            "miejsca do nauki i spotkań. Teraz uczniowie mogą tam pracować po lekcjach, a starsi mieszkańcy "
            "uczestniczą w bezpłatnych zajęciach. Z drugiej strony wieczorem trudno znaleźć miejsce do parkowania. "
            "Moim zdaniem zmiana jest korzystna, ale miasto powinno lepiej zorganizować ruch w tej części dzielnicy."
        ),
    ),
    SpeakingScenario(
        id="group-decision",
        level="B1",
        title="Wspólna decyzja",
        situation="Grupa znajomych planuje wolny weekend. Część chce odpocząć, a część aktywnie spędzić czas.",
        task="Przedstaw oba stanowiska, zaproponuj kompromis i uzasadnij, dlaczego może zadziałać.",
        preparation_seconds=45,
        response_seconds=180,
        outline=("przedstaw obie potrzeby", "zaproponuj konkretny plan", "wyjaśnij zaletę kompromisu"),
        checklist=(
            "Я ясно представил обе позиции без оценки людей.",
            "Я предложил конкретный, выполнимый компромисс.",
            "Аргумент объясняет, почему решение подходит обеим сторонам.",
            "Связки помогают слушателю следить за ходом ответа.",
            "Темп и произношение позволяют понять ключевые мысли.",
        ),
        sample_answer=(
            "Jedna część grupy chce odpocząć po trudnym tygodniu, a druga woli wycieczkę rowerową. Proponuję, "
            "żebyśmy w sobotę rano pojechali na krótką trasę, a po południu odpoczęli nad jeziorem. Osoby, które "
            "nie chcą jechać rowerem, mogłyby spotkać się z nami dopiero nad wodą. Dzięki temu każdy wybierze "
            "odpowiedni poziom aktywności, a mimo to spędzimy część dnia razem."
        ),
    ),
    SpeakingScenario(
        id="b2-hybrid-work-argument",
        level="B2",
        title="Argumentacja w sprawie pracy hybrydowej",
        situation="W firmie trwa dyskusja, czy po pilotażu utrzymać dwa dni w biurze, czy przejść na pełną pracę zdalną.",
        task="Przedstaw swoje stanowisko, podaj dwa konkretne argumenty, odnieś się do obawy drugiej strony i zaproponuj rozwiązanie dla zespołu.",
        preparation_seconds=45,
        response_seconds=180,
        outline=("przedstaw tezę", "podaj dwa argumenty i kontrargument", "zaproponuj praktyczne rozwiązanie"),
        checklist=(
            "Я ясно сформулировал позицию и подкрепил её двумя аргументами.",
            "Я учёл аргумент другой стороны без обесценивания.",
            "Использованы связки уровня B2 (wprawdzie, jednak, biorąc to pod uwagę).",
            "Речь связна и выдержана в профессиональном регистре.",
        ),
        sample_answer=(
            "Wprawdzie pełna praca zdalna oszczędza czas na dojazdy, jednak dwa stałe dni w biurze ułatwiają planowanie "
            "złożonych projektów i szybsze wdrażanie nowych osób. Z drugiej strony rozumiem obawy osób mieszkających daleko "
            "od siedziby. Biorąc to pod uwagę, proponuję jeden wspólny dzień zespołowy w tygodniu oraz elastyczne spotkania projektowe."
        ),
    ),
    SpeakingScenario(
        id="b2-service-complaint-escalation",
        level="B2",
        title="Rzeczowa reklamacja usługi",
        situation="Zamówiona usługa remontowa została wykonana z opóźnieniem i z widoczną usterką, a wykonawca proponuje jedynie drobny rabat.",
        task="Opisz spokojnie problem i jego skutki, uzasadnij, dlaczego sam rabat nie wystarcza, i przedstaw konkretne oczekiwania wraz z terminem.",
        preparation_seconds=45,
        response_seconds=180,
        outline=("opisz stan faktyczny", "wyjaśnij, czemu rabat nie wystarcza", "określ oczekiwanie i termin"),
        checklist=(
            "Я изложил факты спокойно и без эмоциональных обвинений.",
            "Я обосновал, почему частичная скидка не решает проблему.",
            "Ожидаемый результат и конкретный срок названы однозначно.",
        ),
        sample_answer=(
            "Dzień dobry, doceniam propozycję rabatu, jednak usterka wpływa na codzienne korzystanie z pomieszczenia "
            "i wymaga poprawki technicznej, a nie wyłącznie obniżenia ceny. Umowa przewidywała zakończenie prac do piątku, "
            "dlatego oczekuję usunięcia usterki najpóźniej do końca przyszłego tygodnia albo pisemnego potwierdzenia nowego terminu."
        ),
    ),
    SpeakingScenario(
        id="c1-stakeholder-mediation",
        level="C1",
        title="Mediacja interesów w sporze publicznym",
        situation="Prowadzisz spotkanie mieszkańców i przedsiębiorców dotyczące przebudowy ulicy handlowej. Obie strony mają silne, częściowo sprzeczne argumenty.",
        task="Podsumuj krótko oba stanowiska, wskaż wspólny mianownik i zaproponuj dwuetapowy pilotaż z jasnym kryterium oceny.",
        preparation_seconds=60,
        response_seconds=210,
        outline=("nazwij oba stanowiska bez oceniania", "wskaż obszar wspólny", "zaproponuj pilotaż i kryterium oceny"),
        checklist=(
            "Я разграничил факты, интересы сторон и проверяемые условия пилота.",
            "Использованы точные связки уступки и следствия (wprawdzie, tym niemniej, pod warunkiem że).",
            "Тон модератора нейтрален и помогает снизить напряжение.",
        ),
        sample_answer=(
            "Z jednej strony mieszkańcy słusznie podkreślają potrzebę ograniczenia hałasu i poprawy bezpieczeństwa pieszych. "
            "Z drugiej strony lokalni przedsiębiorcy obawiają się utrudnień dla dostaw i spadku liczby klientów. "
            "Wspólnym celem obu grup jest jednak żywa, dostępna ulica. Proponuję trzymiesięczny pilotaż z wyznaczonymi oknami "
            "dla dostaw oraz późniejszą oceną na podstawie danych o ruchu i obrotach."
        ),
    ),
    SpeakingScenario(
        id="c2-nuanced-defense",
        level="C2",
        title="Obrona złożonej tezy z zastrzeżeniami",
        situation="Podczas debaty eksperckiej bronisz tezy, że automatyzacja pracy biurowej nie musi obniżać jakości usług, pod warunkiem zachowania ludzkiego nadzoru.",
        task="Przedstaw tezę, odpowiedz na kontrargument dotyczący utraty odpowiedzialności, wprowadź precyzyjne zastrzeżenia i zamknij wypowiedź wyważoną konkluzją.",
        preparation_seconds=60,
        response_seconds=240,
        outline=("sformułuj precyzyjną tezę", "odeprzyj kontrargument z zastrzeżeniem", "zamknij wyważoną konkluzją"),
        checklist=(
            "Тезис защищён без категоричных обобщений и с ясными оговорками.",
            "Ответ на контраргумент учитывает его сильную сторону.",
            "Лексика, регистр и ритм речи соответствуют уровню экспертной дискуссии C2.",
        ),
        sample_answer=(
            "Automatyzacja może podnieść spójność i szybkość obsługi, należy jednak wyraźnie zastrzec, że nie zastępuje ona "
            "odpowiedzialności instytucjonalnej. Zarzut rozmycia odpowiedzialności jest zasadny wyłącznie wtedy, gdy system działa "
            "bez przejrzystej ścieżki odwoławczej. W ostatecznym rozrachunku o jakości decyduje nie samo narzędzie, lecz standard "
            "nadzoru oraz możliwość rzetelnej weryfikacji każdej decyzji."
        ),
    ),
)


SPEAKING_SCENARIOS += tuple(
    SpeakingScenario(id="visual-" + task.id, level="B1", title=task.title,
        situation="", task=task.prompt, preparation_seconds=45, response_seconds=180,
        outline=task.checklist, checklist=task.checklist, sample_answer="",
        image=task.image, image_alt=task.image_alt, image_description=task.image_description,
        dialogue_turns=task.dialogue_turns)
    for task in training_speaking_tasks(SimpleNamespace(speaking_prompt=""), 9, interactive=True)[1:]
)


def validate_answer(scenario_id: str, option_id: str) -> tuple[InteractionScenario, bool]:
    """Validate identifiers and return the selected scenario and result."""
    scenario = SCENARIOS_BY_ID.get(scenario_id)
    if scenario is None:
        raise ValueError("Неизвестный сценарий.")
    allowed_options = {option.id for option in scenario.options}
    if option_id not in allowed_options:
        raise ValueError("Выберите один из предложенных ответов.")
    return scenario, option_id == scenario.correct_option_id


def validate_sequence_answer(
    scenario_id: str, block_ids: tuple[str, ...]
) -> tuple[SequenceScenario, bool]:
    """Validate a complete permutation of blocks and compare it with the answer."""
    scenario = SEQUENCE_SCENARIOS_BY_ID.get(scenario_id)
    if scenario is None:
        raise ValueError("Неизвестное задание на последовательность.")
    allowed_ids = {block.id for block in scenario.blocks}
    if len(block_ids) != len(scenario.blocks) or set(block_ids) != allowed_ids:
        raise ValueError("Используйте каждый предложенный блок ровно один раз.")
    return scenario, block_ids == scenario.correct_order
