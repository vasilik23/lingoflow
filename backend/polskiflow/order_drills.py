"""Interactive A1-B2 sentence-order trainer across all four web courses."""
from dataclasses import dataclass
import random

from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.practice_drills import _selected_level, drill_copy
from polskiflow.study_mode import active_web_code


@dataclass(frozen=True)
class OrderItem:
    id: str
    tag: str
    tokens: tuple[str, ...]
    hint: dict[str, str]


def _o(oid, tag, sentence, ru, pl, en):
    return OrderItem(oid, tag, tuple(sentence.split()), {"ru": ru, "pl": pl, "en": en})


ORDER_BANK: dict[str, dict[str, tuple[OrderItem, ...]]] = {
    "pl": {
        "A1": (
            _o("pl_o_a1_1", "Кафе", "Poproszę czarną kawę bez cukru.", "Попроси чёрный кофе без сахара.", "Poproś o czarną kawę bez cukru.", "Ask for black coffee without sugar."),
            _o("pl_o_a1_2", "Знакомство", "Mam na imię Anna i mieszkam w Gdańsku.", "Представься и скажи, где живёшь.", "Przedstaw się i powiedz, gdzie mieszkasz.", "Introduce yourself and say where you live."),
            _o("pl_o_a1_3", "Транспорт", "O której odjeżdża pociąg do Krakowa?", "Спроси, во сколько отправляется поезд.", "Zapytaj, o której odjeżdża pociąg.", "Ask what time the train leaves."),
            _o("pl_o_a1_4", "Магазин", "Czy mogę zapłacić kartą przy kasie?", "Спроси, можно ли оплатить картой.", "Zapytaj, czy możesz zapłacić kartą.", "Ask if you can pay by card."),
            _o("pl_o_a1_5", "Город", "Apteka jest blisko dworca głównego.", "Скажи, что аптека рядом с вокзалом.", "Powiedz, że apteka jest blisko dworca.", "Say the pharmacy is near the station."),
            _o("pl_o_a1_6", "Семья", "Moja siostra pracuje w małym biurze.", "Расскажи, где работает сестра.", "Opowiedz, gdzie pracuje siostra.", "Say where your sister works."),
            _o("pl_o_a1_7", "Время", "Spotkanie zaczyna się o dziewiątej rano.", "Назови время начала встречи.", "Podaj godzinę rozpoczęcia spotkania.", "State when the meeting starts."),
            _o("pl_o_a1_8", "Отель", "Zarezerwowałem pokój na dwie noce.", "Скажи о брони на две ночи.", "Powiedz o rezerwacji na dwie noce.", "Mention a booking for two nights."),
            _o("pl_o_a1_9", "Погода", "Dzisiaj na dworze jest bardzo zimno.", "Скажи, что сегодня на улице очень холодно.", "Powiedz, że dziś jest bardzo zimno.", "Say it is very cold outside today."),
            _o("pl_o_a1_10", "Еда", "Poproszę jedną szklankę wody mineralnej.", "Попроси стакан минеральной воды.", "Poproś o szklankę wody mineralnej.", "Ask for a glass of mineral water."),
        ),
        "A2": (
            _o("pl_o_a2_1", "Выходные", "Wczoraj wieczorem poszliśmy razem do kina.", "Расскажи о вчерашнем вечере.", "Opowiedz o wczorajszym wieczorze.", "Describe yesterday evening."),
            _o("pl_o_a2_2", "Погода", "Dzisiaj jest chłodno ale świeci słońce.", "Опиши сегодняшнюю погоду.", "Opisz dzisiejszą pogodę.", "Describe today's weather."),
            _o("pl_o_a2_3", "Покупки", "Ten płaszcz jest cieplejszy niż kurtka.", "Сравни пальто и куртку.", "Porównaj płaszcz i kurtkę.", "Compare the coat and jacket."),
            _o("pl_o_a2_4", "Врач", "Od dwóch dni boli mnie gardło.", "Опиши симптом врачу.", "Opisz objaw lekarzowi.", "Describe a symptom to a doctor."),
            _o("pl_o_a2_5", "Планы", "Jutro rano wyślę raport do zespołu.", "Скажи о планах на завтра.", "Powiedz o planach na jutro.", "State your plan for tomorrow."),
            _o("pl_o_a2_6", "Почта", "Chciałbym wysłać tę paczkę poleconym.", "Попроси отправить посылку заказным.", "Poproś o wysłanie paczki poleconym.", "Ask to send a parcel registered."),
            _o("pl_o_a2_7", "Квартира", "Szukamy cichego mieszkania blisko parku.", "Опиши поиск квартиры.", "Opisz poszukiwanie mieszkania.", "Describe flat hunting."),
            _o("pl_o_a2_8", "Ресторан", "Czy macie wolny stolik przy oknie?", "Спроси о свободном столике.", "Zapytaj o wolny stolik.", "Ask for a free table."),
            _o("pl_o_a2_9", "Дорога", "Proszę iść prosto i skręcić w lewo.", "Объясни дорогу: прямо и налево.", "Wskaż drogę: prosto i w lewo.", "Give directions: straight and left."),
            _o("pl_o_a2_10", "Приглашение", "Spotkajmy się o szóstej przed muzeum.", "Предложи встретиться в шесть у музея.", "Zaproponuj spotkanie przed muzeum.", "Suggest meeting at six at the museum."),
        ),
        "B1": (
            _o("pl_o_b1_1", "Условие", "Gdybym miał więcej czasu pojechałbym nad morze.", "Вырази условие с «gdybym».", "Wyraź warunek z «gdybym».", "Express a conditional with «gdybym»."),
            _o("pl_o_b1_2", "Работа", "Uczę się polskiego żeby swobodnie rozmawiać w pracy.", "Назови цель изучения языка.", "Podaj cel nauki języka.", "State your learning goal."),
            _o("pl_o_b1_3", "Уступка", "Mimo silnego deszczu dotarliśmy na czas.", "Скажи, что пришли вовремя несмотря на дождь.", "Powiedz, że dotarliście na czas mimo deszczu.", "Say you arrived on time despite rain."),
            _o("pl_o_b1_4", "Пассив", "Nowy regulamin został wczoraj oficjalnie ogłoszony.", "Скажи об официальном объявлении правил.", "Powiedz o ogłoszeniu regulaminu.", "State the rules were announced."),
            _o("pl_o_b1_5", "Команда", "To jest projekt o którym rozmawialiśmy.", "Соедини части придаточным «o którym».", "Połącz zdania zaimkiem «o którym».", "Link clauses with «o którym»."),
            _o("pl_o_b1_6", "Сервис", "Prosimy o przesłanie potwierdzenia do piątku.", "Попроси прислать подтверждение.", "Poproś o przesłanie potwierdzenia.", "Ask for confirmation by Friday."),
            _o("pl_o_b1_7", "Опыт", "Wcześniej pracowałem przez trzy lata w logistyce.", "Расскажи о прошлом опыте.", "Opowiedz o wcześniejszym doświadczeniu.", "Describe past work experience."),
            _o("pl_o_b1_8", "Совет", "Na twoim miejscu sprawdziłbym warunki umowy.", "Дай совет на тему договора.", "Udziel rady dotyczącej umowy.", "Give advice about a contract."),
            _o("pl_o_b1_9", "Финансы", "Chciałbym zmienić obecny plan na inny.", "Скажи о желании сменить тариф.", "Powiedz o zmianie planu.", "Ask to switch your current plan."),
            _o("pl_o_b1_10", "Встреча", "Przepraszam ale musimy przełożyć spotkanie.", "Вежливо предложи перенести встречу.", "Uprzejmie przełóż spotkanie.", "Politely reschedule the meeting."),
        ),
        "B2": (
            _o("pl_o_b2_1", "Анализ", "Czytając umowę warto dokładnie sprawdzić wszystkie terminy.", "Сформулируй совет с деепричастием.", "Użyj imiesłowu przysłówkowego «Czytając».", "Use the adverbial participle «Czytając»."),
            _o("pl_o_b2_2", "Отчёт", "W raporcie zwrócono uwagę na koszty energii.", "Используй безличную форму «zwrócono».", "Użyj formy bezosobowej «zwrócono».", "Use impersonal «zwrócono»."),
            _o("pl_o_b2_3", "Зависимость", "Ostateczna decyzja zależy od wyników audytu.", "Укажи зависимость решения от аудита.", "Wskaż zależność decyzji od audytu.", "State decision depends on audit."),
            _o("pl_o_b2_4", "Дискуссия", "Pomimo wzrostu cen sprzedaż utrzymała poziom.", "Вырази уступку с «Pomimo».", "Wyraź przyzwolenie z «Pomimo».", "Express concession with «Pomimo»."),
            _o("pl_o_b2_5", "Условие III", "Gdybyśmy przeanalizowali dane wcześniej uniknęlibyśmy błędu.", "Построй нереальное условие в прошлом.", "Zbuduj warunek nierzeczywisty w przeszłości.", "Build a past unreal conditional."),
            _o("pl_o_b2_6", "Процессы", "Projekt jest obecnie realizowany przez dwa zespoły.", "Опиши текущий пассивный процесс.", "Opisz trwającą stronę bierną.", "Describe an ongoing passive process."),
            _o("pl_o_b2_7", "Право", "Pod warunkiem zgody stron aneks wejdzie w życie.", "Сформулируй условие вступления в силу.", "Sformułuj warunek wejścia w życie.", "State condition for taking effect."),
            _o("pl_o_b2_8", "Медиа", "Warto oddzielić sprawdzone fakty od samych opinii.", "Сформулируй тезис о фактах и мнениях.", "Oddziel fakty od opinii.", "Separate facts from opinions."),
            _o("pl_o_b2_9", "Этика", "Nadzór człowieka pozostaje kluczowy dla zaufania.", "Скажи о роли контроля человека.", "Podkreśl rolę nadzoru człowieka.", "Stress human oversight for trust."),
            _o("pl_o_b2_10", "Климат", "Zielone przestrzenie obniżają temperaturę w miastach.", "Скажи, что зелёные зоны снижают жару.", "Powiedz o wpływie zieleni na temperaturę.", "Say green spaces lower city heat."),
        ),
    },
    "es": {
        "A1": (
            _o("es_o_a1_1", "Кафе", "Quiero un café con leche por favor.", "Закажи кофе с молоком.", "Zamów kawę z mlekiem.", "Order coffee with milk."),
            _o("es_o_a1_2", "Город", "La estación está cerca del centro.", "Скажи, что вокзал рядом с центром.", "Powiedz, że dworzec jest blisko centrum.", "Say the station is near downtown."),
            _o("es_o_a1_3", "Учёба", "Nosotros estudiamos español todos los días.", "Скажи, что вы учите испанский каждый день.", "Powiedz, że uczycie się hiszpańskiego codziennie.", "Say you study Spanish every day."),
            _o("es_o_a1_4", "Отель", "Tengo una reserva para dos noches.", "Скажи о брони на две ночи.", "Powiedz o rezerwacji na dwie noce.", "Mention a two-night booking."),
            _o("es_o_a1_5", "Магазин", "Cuánto cuesta este billete de metro?", "Спроси цену билета на метро.", "Zapytaj o cenę biletu na metro.", "Ask the price of a metro ticket."),
            _o("es_o_a1_6", "Интересы", "A mí me gusta viajar en tren.", "Скажи, что любишь ездить на поезде.", "Powiedz, że lubisz podróżować pociągiem.", "Say you like travelling by train."),
            _o("es_o_a1_7", "Работа", "Voy al trabajo en autobús cada mañana.", "Скажи, как добираешься на работу.", "Powiedz, czym jeździsz do pracy.", "Say how you commute to work."),
            _o("es_o_a1_8", "Планы", "Mañana voy a visitar el museo.", "Скажи о плане посетить музей завтра.", "Powiedz o jutrzejszej wizycie w muzeum.", "Say you will visit the museum tomorrow."),
            _o("es_o_a1_9", "Погода", "Hoy hace sol y buen tiempo.", "Опиши солнечную погоду сегодня.", "Opisz dzisiejszą słoneczną pogodę.", "Describe sunny weather today."),
            _o("es_o_a1_10", "Дом", "Mi apartamento es luminoso y tranquilo.", "Опиши светлую и тихую квартиру.", "Opisz jasne i ciche mieszkanie.", "Describe a bright and quiet flat."),
        ),
        "A2": (
            _o("es_o_a2_1", "Прошлое", "Ayer fuimos al museo con mis amigos.", "Расскажи о вчерашнем походе в музей.", "Opowiedz o wczorajszej wizycie w muzeum.", "Describe yesterday's museum trip."),
            _o("es_o_a2_2", "Работа", "Esta semana he tenido mucho trabajo.", "Скажи о загруженной неделе.", "Powiedz o pracowitym tygodniu.", "Mention a busy week."),
            _o("es_o_a2_3", "Сравнение", "Este hotel es más tranquilo que aquel.", "Сравни два отеля.", "Porównaj dwa hotele.", "Compare two hotels."),
            _o("es_o_a2_4", "Подарки", "Este informe es para la directora.", "Укажи получателя отчёта.", "Wskaż odbiorcę raportu.", "Specify who the report is for."),
            _o("es_o_a2_5", "Режим", "Normalmente me despierto a las siete.", "Скажи, во сколько обычно просыпаешься.", "Powiedz, o której zwykle się budzisz.", "Say when you usually wake up."),
            _o("es_o_a2_6", "Помощь", "Sabes dónde está la farmacia más cercana?", "Спроси, где ближайшая аптека.", "Zapytaj o najbliższą aptekę.", "Ask where the nearest pharmacy is."),
            _o("es_o_a2_7", "Жильё", "El año próximo alquilaremos un piso nuevo.", "Скажи о планах аренды в будущем году.", "Powiedz o planach wynajmu w przyszłym roku.", "State next year's rental plans."),
            _o("es_o_a2_8", "Транспорт", "El lunes tuve que esperar el tren.", "Скажи, что в понедельник пришлось ждать поезд.", "Powiedz, że w poniedziałek czekałeś na pociąg.", "Say you had to wait for the train."),
            _o("es_o_a2_9", "Почта", "Quiero enviar este paquete a Madrid.", "Скажи о желании отправить посылку в Мадрид.", "Powiedz o wysłaniu paczki do Madrytu.", "Say you want to send a parcel to Madrid."),
            _o("es_o_a2_10", "Ресторан", "La cuenta por favor para la mesa.", "Попроси счёт за столик.", "Poproś o rachunek do stolika.", "Ask for the bill for the table."),
        ),
        "B1": (
            _o("es_o_b1_1", "Надежда", "Espero que haga buen tiempo mañana.", "Вырази надежду на хорошую погоду.", "Wyraź nadzieję na dobrą pogodę.", "Express hope for good weather."),
            _o("es_o_b1_2", "Совет", "En tu lugar hablaría con el equipo.", "Дай совет коллеге.", "Udziel rady koledze.", "Give advice to a colleague."),
            _o("es_o_b1_3", "Опыт", "Llevo dos años trabajando en este proyecto.", "Скажи, сколько уже работаешь над проектом.", "Powiedz, jak długo pracujesz nad projektem.", "Say how long you've worked on it."),
            _o("es_o_b1_4", "Просьба", "Te recomiendo que leas el contrato completo.", "Посоветуй прочитать весь договор.", "Poleć przeczytanie całej umowy.", "Recommend reading the full contract."),
            _o("es_o_b1_5", "Привычки", "Cuando vivía allí caminaba al trabajo.", "Расскажи о прошлой привычке.", "Opowiedz o dawnym nawyku.", "Describe a past habit."),
            _o("es_o_b1_6", "Процесс", "Ahora mismo estamos revisando los últimos detalles.", "Скажи, что сейчас проверяете детали.", "Powiedz, że teraz sprawdzacie szczegóły.", "Say you are reviewing details now."),
            _o("es_o_b1_7", "Новость", "El tren acaba de llegar al andén.", "Скажи, что поезд только что прибыл.", "Powiedz, że pociąg właśnie przyjechał.", "Say the train has just arrived."),
            _o("es_o_b1_8", "Уступка", "Salimos a caminar aunque llueva un poco.", "Скажи о прогулке, даже если пойдёт дождь.", "Powiedz o spacerze, nawet jeśli popada.", "Say you'll walk even if it rains."),
            _o("es_o_b1_9", "Документы", "He enviado todos los documentos por correo.", "Скажи об отправке всех документов.", "Powiedz o wysłaniu wszystkich dokumentów.", "Say you sent all documents by email."),
            _o("es_o_b1_10", "Финансы", "Podría cambiar mi plan este mes?", "Спроси о смене тарифа в этом месяце.", "Zapytaj o zmianę planu w tym miesiącu.", "Ask about changing your plan."),
        ),
        "B2": (
            _o("es_o_b2_1", "Условие II", "Si tuviéramos más presupuesto ampliaríamos el equipo.", "Построй условие 2-го типа о бюджете.", "Zbuduj drugi okres warunkowy o budżecie.", "Build a 2nd conditional on budget."),
            _o("es_o_b2_2", "Уступка", "A pesar de las dificultades cumplimos el plazo.", "Скажи о выполнении срока несмотря на трудности.", "Powiedz o dotrzymaniu terminu mimo trudności.", "Say you met the deadline despite issues."),
            _o("es_o_b2_3", "Прошедшее", "Cuando llegué la reunión ya había terminado.", "Укажи, что встреча уже закончилась.", "Wskaż, że spotkanie już się skończyło.", "State the meeting had already ended."),
            _o("es_o_b2_4", "Пассив", "El acuerdo fue firmado por ambas partes.", "Скажи о подписании соглашения сторонами.", "Powiedz o podpisaniu umowy przez strony.", "Say the agreement was signed by both."),
            _o("es_o_b2_5", "Сроки", "Para el viernes ya habremos entregado todo.", "Скажи о завершении к пятнице.", "Powiedz o oddaniu wszystkiego do piątku.", "Say everything will be delivered by Friday."),
            _o("es_o_b2_6", "Поиск", "Buscamos a alguien que hable dos idiomas.", "Опиши требование к кандидату.", "Opisz wymaganie wobec kandydata.", "Describe a requirement for a candidate."),
            _o("es_o_b2_7", "Решения", "En esta empresa se toman decisiones con datos.", "Скажи, что решения опираются на данные.", "Powiedz, że decyzje opierają się na danych.", "Say decisions are data-driven."),
            _o("es_o_b2_8", "Время", "En cuanto recibamos confirmación empezaremos la fase.", "Скажи о старте сразу после подтверждения.", "Powiedz o starcie po otrzymaniu potwierdzenia.", "Say you'll start once confirmed."),
            _o("es_o_b2_9", "Риски", "Necesitamos evaluar los riesgos antes de lanzar.", "Скажи о необходимости оценить риски.", "Powiedz o potrzebie oceny ryzyka.", "Say we must assess risks before launch."),
            _o("es_o_b2_10", "Приватность", "Protegemos los datos personales con reglas claras.", "Скажи о защите данных ясными правилами.", "Powiedz o ochronie danych jasnymi zasadami.", "Say personal data is protected by clear rules."),
        ),
    },
    "it-pilot": {
        "A1": (
            _o("it_o_a1_1", "Кафе", "Vorrei un caffè macchiato per favore.", "Закажи кофе макиато.", "Zamów kawę macchiato.", "Order a macchiato coffee."),
            _o("it_o_a1_2", "Вокзал", "Il treno per Firenze parte dal binario quattro.", "Скажи, с какой платформы уходит поезд.", "Powiedz, z którego peronu odjeżdża pociąg.", "Say which platform the train leaves from."),
            _o("it_o_a1_3", "Знакомство", "Mi chiamo Marco e lavoro a Milano.", "Представься и назови город работы.", "Przedstaw się i podaj miasto pracy.", "Introduce yourself and your city."),
            _o("it_o_a1_4", "Покупки", "Posso pagare con la carta di credito?", "Спроси об оплате картой.", "Zapytaj o płatność kartą.", "Ask to pay by card."),
            _o("it_o_a1_5", "Отель", "A che ora servono la colazione?", "Спроси, во сколько подают завтрак.", "Zapytaj, o której podają śniadanie.", "Ask what time breakfast is served."),
            _o("it_o_a1_6", "Город", "In questa piazza ci sono due farmacie.", "Скажи про две аптеки на площади.", "Powiedz o dwóch aptekach na placu.", "Mention two pharmacies on the square."),
            _o("it_o_a1_7", "Транспорт", "Vado al lavoro in autobus ogni mattina.", "Скажи, что ездишь на работу на автобусе.", "Powiedz, że jeździsz do pracy autobusem.", "Say you commute by bus."),
            _o("it_o_a1_8", "Интересы", "Mi piace molto ascoltare musica italiana.", "Скажи, что любишь итальянскую музыку.", "Powiedz, że lubisz włoską muzykę.", "Say you like Italian music."),
            _o("it_o_a1_9", "Погода", "Oggi fa freddo ma c’è il sole.", "Скажи, что холодно, но солнечно.", "Powiedz, że jest zimno, ale słonecznie.", "Say it is cold but sunny today."),
            _o("it_o_a1_10", "Еда", "Vorrei un bicchiere d’acqua naturale.", "Попроси стакан воды без газа.", "Poproś o szklankę wody niegazowanej.", "Ask for a glass of still water."),
        ),
        "A2": (
            _o("it_o_a2_1", "Выходные", "Sabato scorso siamo andati a Bologna insieme.", "Расскажи о поездке в Болонью.", "Opowiedz o wyjeździe do Bolonii.", "Describe a trip to Bologna."),
            _o("it_o_a2_2", "Ресторан", "Vorrei prenotare un tavolo per quattro persone.", "Забронируй столик на четверых.", "Zarezerwuj stolik dla czterech osób.", "Book a table for four."),
            _o("it_o_a2_3", "Покупки", "Hai comprato il pane? Sì l’ho comprato.", "Ответь, используя местоимение «l’».", "Odpowiedz z zaimkiem «l’».", "Answer using pronoun «l’»."),
            _o("it_o_a2_4", "Прошлое", "Da bambino andavo sempre in bicicletta.", "Расскажи о детской привычке.", "Opowiedz o dawnym nawyku.", "Describe a childhood habit."),
            _o("it_o_a2_5", "Планы", "La settimana prossima inizieremo il nuovo progetto.", "Скажи о старте проекта на следующей неделе.", "Powiedz o starcie projektu w przyszłym tygodniu.", "State next week's project start."),
            _o("it_o_a2_6", "Сравнение", "Il treno veloce costa più dell’autobus.", "Сравни стоимость поезда и автобуса.", "Porównaj cenę pociągu i autobusu.", "Compare train and bus prices."),
            _o("it_o_a2_7", "Режим", "Ogni mattina mi sveglio alle sette.", "Скажи о времени пробуждения.", "Powiedz, o której się budzisz.", "Say when you wake up."),
            _o("it_o_a2_8", "Врач", "Ieri non sono potuto uscire per febbre.", "Скажи, что не смог выйти из-за температуры.", "Powiedz, że nie mogłeś wyjść z powodu gorączki.", "Say you couldn't go out due to fever."),
            _o("it_o_a2_9", "Музей", "Vorrei due biglietti con audioguida inclusa.", "Попроси два билета с аудиогидом.", "Poproś o dwa bilety z audioprzewodnikiem.", "Ask for two tickets with audio guide."),
            _o("it_o_a2_10", "Ужин", "Grazie mille per l’invito a cena.", "Поблагодари за приглашение на ужин.", "Podziękuj za zaproszenie na kolację.", "Thank for the dinner invitation."),
        ),
        "B1": (
            _o("it_o_b1_1", "Совет", "Al tuo posto chiamerei subito l’assistenza.", "Дай совет обратиться в поддержку.", "Poradź kontakt ze wsparciem.", "Advise calling support right away."),
            _o("it_o_b1_2", "Мнение", "Penso che questo contratto sia molto chiaro.", "Вырази мнение с congiuntivo.", "Wyraź opinię z congiuntivo.", "Express an opinion with subjunctive."),
            _o("it_o_b1_3", "Работа", "In questo momento stiamo preparando la presentazione.", "Скажи, что сейчас готовите презентацию.", "Powiedz, że przygotowujecie prezentację.", "Say you're preparing a presentation."),
            _o("it_o_b1_4", "Аренда", "Prima di firmare controlliamo tutte le clausole.", "Предложи проверить пункты перед подписью.", "Zaproponuj sprawdzenie klauzul przed podpisem.", "Suggest checking clauses before signing."),
            _o("it_o_b1_5", "Вокзал", "Quando siamo arrivati il treno era partito.", "Скажи, что поезд уже ушёл.", "Powiedz, że pociąg już odjechał.", "Say the train had already left."),
            _o("it_o_b1_6", "Офис", "L’azienda per cui lavoro ha uffici ovunque.", "Соедини части с «per cui».", "Połącz zdania z «per cui».", "Link clauses with «per cui»."),
            _o("it_o_b1_7", "Поездки", "Vai spesso a Milano? Ci vado sempre.", "Ответь с частицей места «ci».", "Odpowiedz z zaimkiem «ci».", "Answer using adverbial «ci»."),
            _o("it_o_b1_8", "Запрос", "Signora firmi pure questo modulo qui.", "Вежливо попроси подписать форму.", "Uprzejmie poproś o podpis.", "Politely ask to sign the form."),
            _o("it_o_b1_9", "Привычки", "Cerco di camminare almeno trenta minuti.", "Скажи, что стараешься гулять 30 минут.", "Powiedz, że starasz się spacerować.", "Say you try to walk 30 minutes."),
            _o("it_o_b1_10", "Спринт", "Siamo pronti per la prossima fase.", "Скажи о готовности к следующему этапу.", "Powiedz o gotowości do kolejnego etapu.", "Say you're ready for the next phase."),
        ),
        "B2": (
            _o("it_o_b2_1", "Условие II", "Se avessimo più tempo approfondiremmo la ricerca.", "Построй условие 2-го типа.", "Zbuduj drugi okres warunkowy.", "Build a 2nd conditional."),
            _o("it_o_b2_2", "Условие III", "Se avessi letto prima non avrei sbagliato.", "Построй нереальное условие в прошлом.", "Zbuduj warunek nierealny w przeszłości.", "Build a past unreal conditional."),
            _o("it_o_b2_3", "Пассив", "Il nuovo piano è stato approvato ieri.", "Скажи об утверждении плана вчера.", "Powiedz o zatwierdzeniu planu wczoraj.", "Say the plan was approved yesterday."),
            _o("it_o_b2_4", "Уступка", "Nonostante le risorse limitate abbiamo rispettato i tempi.", "Скажи о соблюдении сроков несмотря на ресурсы.", "Powiedz o dotrzymaniu terminu mimo ograniczeń.", "Say you met deadlines despite limits."),
            _o("it_o_b2_5", "Процессы", "Avendo controllato i dati pubblichiamo il rapporto.", "Используй деепричастие «Avendo controllato».", "Użyj imiesłowu «Avendo controllato».", "Use past gerund «Avendo controllato»."),
            _o("it_o_b2_6", "Цель", "Al fine di evitare ritardi inviate oggi.", "Используй оборот «Al fine di».", "Użyj zwrotu «Al fine di».", "Use formal «Al fine di»."),
            _o("it_o_b2_7", "Этика", "La trasparenza dei criteri rafforza la fiducia.", "Скажи о связи прозрачности и доверия.", "Powiedz o wpływie przejrzystości na zaufanie.", "State transparency strengthens trust."),
            _o("it_o_b2_8", "Команда", "In questo reparto si lavora in asincrono.", "Используй безличное «si lavora».", "Użyj bezosobowego «si lavora».", "Use impersonal «si lavora»."),
            _o("it_o_b2_9", "Климат", "Servono investimenti pubblici a lungo termine.", "Скажи о необходимости долгосрочных инвестиций.", "Powiedz o potrzebie długich inwestycji.", "Say long-term public investments are needed."),
            _o("it_o_b2_10", "Приватность", "L’utente può revocare il consenso subito.", "Скажи, что пользователь может отозвать согласие.", "Powiedz o możliwości cofnięcia zgody.", "Say the user can revoke consent."),
        ),
    },
    "en": {
        "A1": (
            _o("en_o_a1_1", "Café", "I would like a coffee with milk.", "Закажи кофе с молоком.", "Zamów kawę z mlekiem.", "Order coffee with milk."),
            _o("en_o_a1_2", "Hotel", "I have a reservation for two nights.", "Скажи о брони на две ночи.", "Powiedz o rezerwacji na dwie noce.", "Mention a two-night booking."),
            _o("en_o_a1_3", "Directions", "Go straight and turn left at the corner.", "Объясни дорогу: прямо и налево.", "Wskaż drogę: prosto i w lewo.", "Give directions: straight and left."),
            _o("en_o_a1_4", "Shopping", "Can I pay by card at the counter?", "Спроси об оплате картой на кассе.", "Zapytaj o płatność kartą przy kasie.", "Ask to pay by card."),
            _o("en_o_a1_5", "Time", "Breakfast is served from seven to ten.", "Назови время завтрака.", "Podaj godziny śniadania.", "State breakfast hours."),
            _o("en_o_a1_6", "Routine", "I usually wake up at seven o'clock.", "Скажи, во сколько обычно просыпаешься.", "Powiedz, o której zwykle wstajesz.", "Say when you usually wake up."),
            _o("en_o_a1_7", "Town", "There are two pharmacies on this street.", "Скажи про две аптеки на этой улице.", "Powiedz o dwóch aptekach na tej ulicy.", "Mention two pharmacies on this street."),
            _o("en_o_a1_8", "Intro", "She lives in London with her sister.", "Скажи, где и с кем она живёт.", "Powiedz, gdzie i z kim mieszka.", "Say where and with whom she lives."),
            _o("en_o_a1_9", "Home", "Our new flat is bright and quiet.", "Опиши светлую и тихую квартиру.", "Opisz jasne i ciche mieszkanie.", "Describe a bright and quiet flat."),
            _o("en_o_a1_10", "Weather", "Take an umbrella because it might rain.", "Предупреди взять зонт на случай дождя.", "Przypomnij o parasolu na wypadek deszczu.", "Remind to take an umbrella."),
        ),
        "A2": (
            _o("en_o_a2_1", "Weekend", "Yesterday we visited the Roman Baths museum.", "Расскажи о вчерашнем визите в музей.", "Opowiedz o wczorajszej wizycie w muzeum.", "Describe yesterday's museum visit."),
            _o("en_o_a2_2", "Health", "I have had a sore throat since Monday.", "Скажи о боли в горле с понедельника.", "Powiedz o bólu gardła od poniedziałku.", "Say you've had a sore throat since Monday."),
            _o("en_o_a2_3", "Transport", "The express train is faster than the bus.", "Сравни скорый поезд и автобус.", "Porównaj pociąg ekspresowy i autobus.", "Compare the express train and bus."),
            _o("en_o_a2_4", "Plans", "We are going to visit Rome in May.", "Скажи о планах поехать в Рим в мае.", "Powiedz o planach wyjazdu do Rzymu.", "State plans to visit Rome in May."),
            _o("en_o_a2_5", "Restaurant", "We booked a quiet table for two.", "Скажи о брони тихого столика на двоих.", "Powiedz o rezerwacji stolika dla dwojga.", "Say you booked a quiet table for two."),
            _o("en_o_a2_6", "Post", "How long does tracked delivery usually take?", "Спроси о сроке отслеживаемой доставки.", "Zapytaj o czas dostawy rejestrowanej.", "Ask how long tracked delivery takes."),
            _o("en_o_a2_7", "Condition", "If it rains tomorrow we will stay indoors.", "Построй реальное условие на завтра.", "Zbuduj pierwszy okres warunkowy.", "Build a 1st conditional."),
            _o("en_o_a2_8", "Advice", "You should check the platform screen first.", "Посоветуй сначала проверить табло.", "Poradź najpierw sprawdzić tablicę.", "Advise checking the platform screen."),
            _o("en_o_a2_9", "Flights", "Boarding starts twenty minutes before departure.", "Назови время начала посадки.", "Podaj czas rozpoczęcia boardingu.", "State when boarding begins."),
            _o("en_o_a2_10", "Pharmacy", "Take one tablet after each meal.", "Скажи принимать по таблетке после еды.", "Powiedz, aby brać tabletkę po posiłku.", "Advise taking a tablet after meals."),
        ),
        "B1": (
            _o("en_o_b1_1", "Work", "They decided to switch to hybrid work.", "Скажи о решении перейти на гибридный график.", "Powiedz o przejściu na pracę hybrydową.", "Say they switched to hybrid work."),
            _o("en_o_b1_2", "Passive", "The weekly report is published every Friday.", "Скажи о еженедельной публикации отчёта.", "Powiedz o publikacji raportu w piątki.", "State the report is published Fridays."),
            _o("en_o_b1_3", "Contrast", "Despite the delay everyone arrived on time.", "Скажи, что все успели несмотря на задержку.", "Powiedz, że wszyscy zdążyli mimo opóźnienia.", "Say everyone arrived despite the delay."),
            _o("en_o_b1_4", "Habit", "Before the redesign reporting took four hours.", "Скажи, сколько занимали отчёты до редизайна.", "Powiedz, ile trwały raporty przed zmianą.", "Say how long reporting used to take."),
            _o("en_o_b1_5", "Condition", "If we worked remotely we would save time.", "Построй условие 2-го типа об удалёнке.", "Zbuduj drugi okres warunkowy o pracy zdalnej.", "Build a 2nd conditional on remote work."),
            _o("en_o_b1_6", "Rental", "Could you confirm when the deposit is returned?", "Спроси о сроке возврата депозита.", "Zapytaj o termin zwrotu kaucji.", "Ask when the deposit is returned."),
            _o("en_o_b1_7", "Thanks", "Thank you for sharing the agenda early.", "Поблагодари за раннюю отправку повестки.", "Podziękuj za wczesne przesłanie agendy.", "Thank for sharing the agenda early."),
            _o("en_o_b1_8", "Rules", "You don't have to renew it manually.", "Скажи, что вручную продлевать не нужно.", "Powiedz, że nie trzeba przedłużać ręcznie.", "Say manual renewal isn't needed."),
            _o("en_o_b1_9", "Feedback", "I liked the clear structure of your report.", "Похвали понятную структуру отчёта.", "Pochwal przejrzystą strukturę raportu.", "Praise the clear report structure."),
            _o("en_o_b1_10", "Launch", "Clear onboarding improved weekly user retention.", "Скажи, что понятный онбординг поднял удержание.", "Powiedz, że onboarding poprawił retencję.", "Say clear onboarding improved retention."),
        ),
        "B2": (
            _o("en_o_b2_1", "Inversion", "Had we known earlier we would have adjusted.", "Используй инверсию 3-го типа («Had we...»).", "Użyj inwersji w 3. trybie warunkowym.", "Use 3rd-conditional inversion."),
            _o("en_o_b2_2", "Participle", "Facing hotter summers cities plant more trees.", "Построй причастный оборот («Facing...»).", "Użyj imiesłowu czynnego («Facing...»).", "Build a participle clause («Facing...»)."),
            _o("en_o_b2_3", "Deduction", "The office is dark everyone must have left.", "Сделай уверенный вывод о прошлом.", "Wyraź pewną dedukcję o przeszłości.", "Express strong past deduction."),
            _o("en_o_b2_4", "Emphasis", "Not only did costs drop quality also improved.", "Используй инверсию с «Not only».", "Użyj inwersji po «Not only».", "Use negative inversion with «Not only»."),
            _o("en_o_b2_5", "Cleft", "What employees need most is clear criteria.", "Построй wh-расщепление («What ... is»).", "Zbuduj zdanie rozszczepione («What ... is»).", "Build a what-cleft sentence."),
            _o("en_o_b2_6", "Mixed", "If she had accepted she would live here.", "Построй смешанное условие.", "Zbuduj mieszany okres warunkowy.", "Build a mixed conditional."),
            _o("en_o_b2_7", "Policy", "The new standard is expected to take effect.", "Используй пассивную конструкцию ожидания.", "Użyj biernej konstrukcji oczekiwania.", "Use passive reporting structure."),
            _o("en_o_b2_8", "Contrast", "Remote work saves time whereas workshops aid onboarding.", "Противопоставь две части союзом «whereas».", "Przeciwstaw dwa zdania spójnikiem «whereas».", "Contrast two clauses with «whereas»."),
            _o("en_o_b2_9", "Privacy", "We collect only strictly necessary user data.", "Скажи о принципе минимизации данных.", "Powiedz o zasadzie minimalizacji danych.", "State data minimisation clearly."),
            _o("en_o_b2_10", "Macro", "Diversifying revenue reduces exposure to seasonal downturns.", "Скажи, что диверсификация снижает риски.", "Powiedz, że dywersyfikacja ogranicza ryzyko.", "State diversification reduces downturn exposure."),
        ),
    },
}


@never_cache
@require_browser_user
@require_http_methods(["GET", "POST"])
def practice_order_view(request):
    study_lang = active_web_code(request)
    ui_lang = (get_language() or "ru").split("-", 1)[0].lower()
    level, levels = _selected_level(request, study_lang)
    course_bank = ORDER_BANK.get(study_lang, ORDER_BANK["pl"])
    pool_level = level if level in course_bank else "B2"
    pool = course_bank[pool_level]
    by_id = {item.id: item for item in pool}

    results = None
    score = 0

    if request.method == "POST":
        q_ids = [qid for qid in request.POST.getlist("question_ids") if qid in by_id]
        if not q_ids:
            q_ids = [item.id for item in pool[:5]]
        questions = [by_id[qid] for qid in q_ids]
        results = []
        for q in questions:
            raw = " ".join((request.POST.get(f"answer_{q.id}") or "").split())
            expected = " ".join(q.tokens)
            ok = raw == expected
            if ok:
                score += 1
            results.append({
                "id": q.id,
                "tag": q.tag,
                "hint": q.hint.get(ui_lang, q.hint["ru"]),
                "given": raw or "—",
                "expected": expected,
                "is_correct": ok,
            })
    else:
        questions = random.sample(pool, min(5, len(pool)))

    rng = random.Random()
    rendered_questions = []
    for q in questions:
        shuffled = list(q.tokens)
        if len(shuffled) > 1:
            rng.shuffle(shuffled)
            if tuple(shuffled) == q.tokens:
                shuffled = shuffled[1:] + shuffled[:1]
        rendered_questions.append({
            "id": q.id,
            "tag": q.tag,
            "hint": q.hint.get(ui_lang, q.hint["ru"]),
            "shuffled": shuffled,
        })

    return render(request, "practice_order.html", {
        "copy": drill_copy(ui_lang),
        "study_lang": study_lang,
        "lang_attr": "it" if study_lang == "it-pilot" else study_lang,
        "level": pool_level,
        "levels": levels,
        "questions": rendered_questions,
        "results": results,
        "score": score,
        "total": len(questions),
        "practice_url": reverse("practice-hub"),
        "navigation_section_override": "practice",
    })
