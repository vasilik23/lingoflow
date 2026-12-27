"""Interactive A1-B2 sentence-order trainer across all four web courses."""
from dataclasses import dataclass
import random

from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.practice_drills import _selected_level, drill_copy, drill_fallback_notice, record_drill_completion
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
            _o("pl_o_a1_11", "Время", "Spotkanie zaczyna się o dziewiątej.", "Скажи, что встреча начинается в девять.", "Powiedz, że spotkanie zaczyna się o dziewiątej.", "Say the meeting starts at nine."),
            _o("pl_o_a1_12", "Транспорт", "Codziennie jadę do pracy autobusem.", "Скажи, что каждый день ездишь на автобусе.", "Powiedz, że codziennie jeździsz autobusem.", "Say you take the bus every day."),
            _o("pl_o_a1_13", "Город", "Apteka jest blisko dworca głównego.", "Скажи, что аптека рядом с вокзалом.", "Powiedz, że apteka jest blisko dworca.", "Say the pharmacy is near the station."),
            _o("pl_o_a1_14", "Дом", "Mieszkamy w małym mieszkaniu w centrum.", "Опиши небольшую квартиру в центре.", "Opisz małe mieszkanie w centrum.", "Describe a small flat in the centre."),
            _o("pl_o_a1_15", "Учёба", "Uczę się polskiego od miesiąca.", "Скажи, что учишь польский месяц.", "Powiedz, że uczysz się polskiego od miesiąca.", "Say you have studied Polish for a month."),
            _o("pl_o_a1_16", "Покупки", "Kupuję trzy świeże bułki na śniadanie.", "Скажи, что покупаешь три свежие булки.", "Powiedz, że kupujesz trzy świeże bułki.", "Say you're buying three fresh rolls."),
            _o("pl_o_a1_17", "Дом", "Książka leży na dużym stole.", "Скажи, что книга лежит на большом столе.", "Powiedz, że książka leży na stole.", "Say the book is on the big table."),
            _o("pl_o_a1_18", "Кафе", "Piję ciepłą herbatę z cytryną.", "Скажи, что пьёшь чай с лимоном.", "Powiedz, że pijesz herbatę z cytryną.", "Say you're drinking tea with lemon."),
            _o("pl_o_a1_19", "Семья", "Moja siostra mieszka blisko centrum.", "Скажи, что твоя сестра живёт близко к центру.", "Powiedz, że twoja siostra mieszka blisko centrum.", "Say your sister lives near the centre."),
            _o("pl_o_a1_20", "Работа", "Oni są dzisiaj w biurze.", "Скажи, что они сегодня в офисе.", "Powiedz, że oni są dzisiaj w biurze.", "Say they are in the office today."),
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
            _o("pl_o_a2_11", "Погода", "Weź parasol bo zaraz zacznie padać.", "Напомни взять зонт перед дождём.", "Przypomnij o parasolu przed deszczem.", "Remind to take an umbrella before rain."),
            _o("pl_o_a2_12", "Покупки", "Czy mogę zapłacić kartą przy kasie?", "Спроси об оплате картой на кассе.", "Zapytaj o płatność kartą przy kasie.", "Ask to pay by card at checkout."),
            _o("pl_o_a2_13", "Работа", "Wyślę ten raport dzisiaj po południu.", "Пообещай отправить отчёт после обеда.", "Obiecaj wysłać raport po południu.", "Promise to send the report this afternoon."),
            _o("pl_o_a2_14", "Путешествие", "Nasz pociąg odjeżdża z trzeciego peronu.", "Скажи, с какой платформы уходит поезд.", "Powiedz, z którego peronu odjeżdża pociąg.", "Say which platform the train leaves from."),
            _o("pl_o_a2_15", "Здоровье", "Jutro rano mam wizytę u dentysty.", "Скажи о визите к стоматологу утром.", "Powiedz o porannej wizycie u dentysty.", "Mention a morning dentist appointment."),
            _o("pl_o_a2_16", "Дом", "Mieszkamy na drugim piętrze bez windy.", "Скажи, что живёте на втором этаже без лифта.", "Powiedz o mieszkaniu na drugim piętrze.", "Say you live on the second floor without a lift."),
            _o("pl_o_a2_17", "Время", "Wracam do domu za pół godziny.", "Скажи, что вернёшься через полчаса.", "Powiedz, że wracasz za pół godziny.", "Say you'll be home in half an hour."),
            _o("pl_o_a2_18", "Покупки", "W lodówce nie ma już mleka.", "Скажи, что в холодильнике закончилось молоко.", "Powiedz, że w lodówce nie ma mleka.", "Say there is no milk left in the fridge."),
            _o("pl_o_a2_19", "Учёба", "Wczoraj one czytały ciekawą książkę.", "Скажи, что вчера они читали интересную книгу.", "Powiedz, że wczoraj one czytały książkę.", "Say they read an interesting book yesterday."),
            _o("pl_o_a2_20", "Прогулка", "Codziennie chodzę do biura pieszo.", "Скажи, что ходишь в офис пешком каждый день.", "Powiedz, że chodzisz do biura pieszo.", "Say you walk to the office every day."),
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
            _o("pl_o_b1_11", "Договор", "Przeczytałem całą umowę przed podpisaniem.", "Скажи, что прочитал договор до подписи.", "Powiedz o przeczytaniu umowy przed podpisem.", "Say you read the contract before signing."),
            _o("pl_o_b1_12", "Сервис", "Technik naprawi awarię do końca tygodnia.", "Скажи, что техник починит поломку.", "Powiedz, że technik naprawi awarię.", "Say the technician will fix the fault."),
            _o("pl_o_b1_13", "Планы", "Zadzwonię do ciebie jak tylko wrócę.", "Пообещай позвонить сразу по возвращении.", "Obiecaj telefon zaraz po powrocie.", "Promise to call as soon as you return."),
            _o("pl_o_b1_14", "Совет", "Na twoim miejscu sprawdziłbym wszystkie koszty.", "Посоветуй проверить все расходы.", "Doradź sprawdzenie wszystkich kosztów.", "Advise checking all the costs."),
            _o("pl_o_b1_15", "Проект", "Zespół zakończył testy przed terminem.", "Скажи, что команда завершила тесты в срок.", "Powiedz o zakończeniu testów przed terminem.", "Say the team finished testing early."),
            _o("pl_o_b1_16", "Город", "Szukam dobrej restauracji w centrum miasta.", "Скажи, что ищешь хороший ресторан в центре.", "Powiedz, że szukasz dobrej restauracji.", "Say you're looking for a good restaurant."),
            _o("pl_o_b1_17", "Учёба", "Gdybym miał więcej czasu uczyłbym się szybciej.", "Скажи, что с запасом времени учился бы быстрее.", "Powiedz, że z większym czasem uczyłbyś się szybciej.", "Say with more time you'd learn faster."),
            _o("pl_o_b1_18", "Благодарность", "Dziękuję bardzo za pomoc i poświęcony czas.", "Поблагодари за помощь и уделённое время.", "Podziękuj za pomoc i poświęcony czas.", "Thank for the help and time spent."),
            _o("pl_o_b1_19", "Планы", "Powiedział że przyjdzie następnego dnia.", "Скажи, что он пообещал прийти на следующий день.", "Powiedz, że obiecał przyjść następnego dnia.", "Say he promised to come the next day."),
            _o("pl_o_b1_20", "Погода", "Mimo deszczu wyszliśmy na krótki spacer.", "Скажи, что несмотря на дождь вы вышли гулять.", "Powiedz, że mimo deszczu poszliście na spacer.", "Say despite the rain you went for a walk."),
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
            _o("pl_o_b2_11", "Право", "Wobec nowych przepisów zmieniamy procedurę.", "Скажи о смене процедуры из-за правил.", "Powiedz o zmianie procedury wobec przepisów.", "Say you're updating procedure under new rules."),
            _o("pl_o_b2_12", "Аналитика", "Wyniki badań potwierdzają naszą główną hipotezę.", "Скажи, что итоги подтверждают гипотезу.", "Powiedz, że wyniki potwierdzają hipotezę.", "State that results confirm the hypothesis."),
            _o("pl_o_b2_13", "Безопасность", "Kopie zapasowe muszą być szyfrowane regularnie.", "Скажи о регулярном шифровании копий.", "Powiedz o regularnym szyfrowaniu kopii.", "Say backups must be encrypted regularly."),
            _o("pl_o_b2_14", "Медиа", "Warto zawsze weryfikować źródło każdej wiadomości.", "Подчеркни важность проверки источника.", "Podkreśl wagę weryfikacji źródła.", "Stress verifying every news source."),
            _o("pl_o_b2_15", "Экономика", "Dywersyfikacja przychodów ogranicza ryzyko w kryzysie.", "Скажи, что диверсификация снижает риски.", "Powiedz, że dywersyfikacja zmniejsza ryzyko.", "Say revenue diversification reduces crisis risk."),
            _o("pl_o_b2_16", "Документы", "Brakuje nam dwóch dokumentów do wniosku.", "Скажи, что не хватает двух документов для заявки.", "Powiedz, że brakuje dwóch dokumentów.", "Say two documents are missing for the application."),
            _o("pl_o_b2_17", "Логистика", "Z powodu ulewnych deszczów droga była zamknięta.", "Скажи, что дорогу закрыли из-за ливней.", "Powiedz, że drogę zamknięto z powodu deszczów.", "Say the road was closed due to heavy rain."),
            _o("pl_o_b2_18", "Сервис", "Wnioski są rozpatrywane w kolejności zgłoszeń.", "Скажи, что заявки рассматривают по очереди.", "Powiedz, że wnioski rozpatruje się po kolei.", "Say applications are reviewed in order."),
            _o("pl_o_b2_19", "Обучение", "Im więcej ćwiczymy tym pewniej mówimy.", "Скажи: чем больше практикуемся, тем увереннее говорим.", "Powiedz: im więcej ćwiczymy, tym pewniej mówimy.", "Say the more we practise, the more confidently we speak."),
            _o("pl_o_b2_20", "Правила", "W żadnym wypadku nie wolno o tym zapomnieć.", "Подчеркни, что ни в коем случае нельзя забывать.", "Podkreśl, że w żadnym wypadku nie wolno zapomnieć.", "Stress that under no circumstances must we forget."),
        ),
        "C1": (
            _o("pl_o_c1_1", "Процедура", "Sprawdziwszy wszystkie załączniki złożył wniosek w urzędzie.", "Используй деепричастие «Sprawdziwszy».", "Użyj imiesłowu uprzedniego «Sprawdziwszy».", "Use the anterior participle «Sprawdziwszy»."),
            _o("pl_o_c1_2", "Риски", "Decyzję podjęto w oparciu o analizę ryzyka.", "Укажи основание решения с «w oparciu o».", "Wskaż podstawę decyzji z «w oparciu o».", "State the basis using «w oparciu o»."),
            _o("pl_o_c1_3", "Мнение", "Nie sądzę żeby ta zmiana rozwiązała wszystkie problemy.", "Вырази сомнение с «Nie sądzę żeby».", "Wyraź wątpliwość konstrukcją «Nie sądzę żeby».", "Express doubt with «Nie sądzę żeby»."),
            _o("pl_o_c1_4", "Экспертиза", "Eksperci przestrzegają przed pochopnym wyciąganiem wniosków.", "Предупреди против поспешных выводов.", "Ostrzeż przed pochopnymi wnioskami.", "Warn against jumping to conclusions."),
            _o("pl_o_c1_5", "Уступка", "Mimo złożoności problemu udało się wypracować kompromis.", "Скажи о компромиссе несмотря на сложность.", "Powiedz o kompromisie mimo złożoności.", "Say a compromise was reached despite complexity."),
            _o("pl_o_c1_6", "Энергетика", "Zainteresowanie źródłami odnawialnymi stale rośnie.", "Скажи о росте интереса к ВИЭ.", "Powiedz o rosnącym zainteresowaniu OZE.", "State growing interest in renewable sources."),
            _o("pl_o_c1_7", "Условие", "Gdyby nie zmiana przepisów projekt zakończyłby się wcześniej.", "Построй условие с «Gdyby nie».", "Zbuduj warunek z «Gdyby nie».", "Build a conditional with «Gdyby nie»."),
            _o("pl_o_c1_8", "Безопасность", "W komunikacie przypomniano o konieczności aktualizacji haseł.", "Используй безличную форму «przypomniano».", "Użyj formy bezosobowej «przypomniano».", "Use impersonal «przypomniano»."),
        ),
        "C2": (
            _o("pl_o_c2_1", "Регламент", "Wobec braku dowodów postępowanie zostało umorzone.", "Сформулируй юридический вывод с «Wobec».", "Sformułuj wniosek z przyimkiem «Wobec».", "Formulate a formal conclusion with «Wobec»."),
            _o("pl_o_c2_2", "Дискуссия", "Rozwiązanie okazało się skuteczne aczkolwiek wymagało nakładów.", "Используй книжный союз «aczkolwiek».", "Użyj książkowego spójnika «aczkolwiek».", "Use formal concessive «aczkolwiek»."),
            _o("pl_o_c2_3", "Полемика", "Nie twierdzę bynajmniej że obecny model jest bezbłędny.", "Усиль отрицание частицей «bynajmniej».", "Wzmocnij przeczenie partykułą «bynajmniej».", "Reinforce negation with «bynajmniej»."),
            _o("pl_o_c2_4", "Право", "Nowa regulacja jest spójna z dyrektywą europejską.", "Скажи о согласованности с директивой.", "Powiedz o spójności z dyrektywą.", "State alignment with the European directive."),
            _o("pl_o_c2_5", "Отчёт", "Zarówno autor jak i recenzenci przedstawili zbieżne wnioski.", "Объедини подлежащие союзом «Zarówno... jak i...».", "Połącz podmioty konstrukcją «Zarówno... jak i...».", "Combine subjects with «Zarówno... jak i...»."),
            _o("pl_o_c2_6", "Гранты", "To kryterium którego spełnienie warunkuje przyznanie grantu.", "Используй родительный падеж «którego».", "Użyj dopełniacza zaimka «którego».", "Use genitive relative pronoun «którego»."),
            _o("pl_o_c2_7", "Переговоры", "Propozycja spotkała się ze stanowczym sprzeciwem delegatów.", "Скажи о решительном несогласии делегатов.", "Powiedz o stanowczym sprzeciwie delegatów.", "Say the proposal met firm opposition."),
            _o("pl_o_c2_8", "Комиссия", "Doszedłszy do wniosku że dane są niepełne odroczono głosowanie.", "Начни фразу с деепричастия «Doszedłszy».", "Rozpocznij zdanie od «Doszedłszy».", "Begin with the anterior participle «Doszedłszy»."),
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
            _o("es_o_a1_11", "Кафе", "Quisiera un café con leche caliente.", "Закажи горячий кофе с молоком.", "Zamów gorącą kawę z mlekiem.", "Order a hot coffee with milk."),
            _o("es_o_a1_12", "Город", "La farmacia está cerca de la plaza.", "Скажи, что аптека рядом с площадью.", "Powiedz, że apteka jest blisko placu.", "Say the pharmacy is near the square."),
            _o("es_o_a1_13", "Время", "La tienda abre a las nueve.", "Скажи, что магазин открывается в девять.", "Powiedz, że sklep otwiera się o dziewiątej.", "Say the shop opens at nine."),
            _o("es_o_a1_14", "Покупки", "Necesito comprar pan y fruta fresca.", "Скажи, что нужно купить хлеб и фрукты.", "Powiedz, że musisz kupić chleb i owoce.", "Say you need bread and fresh fruit."),
            _o("es_o_a1_15", "Язык", "Estudio español todos los días.", "Скажи, что учишь испанский каждый день.", "Powiedz, że uczysz się hiszpańskiego codziennie.", "Say you study Spanish every day."),
            _o("es_o_a1_16", "Время", "La clase empieza a las tres.", "Скажи, что урок начинается в три.", "Powiedz, że lekcja zaczyna się o trzeciej.", "Say the class starts at three."),
            _o("es_o_a1_17", "Еда", "Yo tengo mucha hambre ahora.", "Скажи, что очень голоден сейчас.", "Powiedz, że jesteś bardzo głodny.", "Say you are very hungry right now."),
            _o("es_o_a1_18", "Покупки", "Voy al supermercado ahora mismo.", "Скажи, что идёшь в супермаркет прямо сейчас.", "Powiedz, że idziesz teraz do supermarketu.", "Say you're going to the supermarket right now."),
            _o("es_o_a1_19", "Книги", "Me gusta este libro azul.", "Скажи, что тебе нравится эта синяя книга.", "Powiedz, że podoba ci się ta niebieska książka.", "Say you like this blue book."),
            _o("es_o_a1_20", "Дом", "Por la mañana me levanto temprano.", "Скажи, что утром встаёшь рано.", "Powiedz, że rano wstajesz wcześnie.", "Say you get up early in the morning."),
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
            _o("es_o_a2_11", "Транспорт", "El tren llega al andén número dos.", "Скажи, на какой путь прибывает поезд.", "Powiedz, na który peron wjeżdża pociąg.", "Say which platform the train arrives at."),
            _o("es_o_a2_12", "Погода", "Mañana hará sol en toda la costa.", "Скажи, что завтра будет солнечно.", "Powiedz, że jutro będzie słonecznie.", "Say tomorrow will be sunny on the coast."),
            _o("es_o_a2_13", "Здоровье", "Tome una pastilla después de cada comida.", "Посоветуй принимать таблетку после еды.", "Doradź branie tabletki po posiłku.", "Advise taking a pill after each meal."),
            _o("es_o_a2_14", "Планы", "El sábado vamos a visitar el museo.", "Скажи о походе в музей в субботу.", "Powiedz o wyjściu do muzeum w sobotę.", "Mention visiting the museum on Saturday."),
            _o("es_o_a2_15", "Работа", "Enviaré el correo antes del mediodía.", "Пообещай отправить письмо до полудня.", "Obiecaj wysłać maila przed południem.", "Promise to send the email before noon."),
            _o("es_o_a2_16", "Поездка", "Me gusta mucho viajar en tren.", "Скажи, что тебе нравится ездить поездом.", "Powiedz, że lubisz podróżować pociągiem.", "Say you enjoy travelling by train."),
            _o("es_o_a2_17", "Благодарность", "Muchas gracias por tu ayuda hoy.", "Поблагодари за сегодняшнюю помощь.", "Podziękuj za dzisiejszą pomoc.", "Thank for today's help."),
            _o("es_o_a2_18", "Время", "Acabo de llegar hace cinco minutos.", "Скажи, что только что пришёл пять минут назад.", "Powiedz, że właśnie przyszedłeś pięć minut temu.", "Say you just arrived five minutes ago."),
            _o("es_o_a2_19", "Работа", "Tengo mucho trabajo esta semana.", "Скажи, что на этой неделе много работы.", "Powiedz, że masz dużo pracy w tym tygodniu.", "Say you have a lot of work this week."),
            _o("es_o_a2_20", "Чат", "Ahora estoy escribiendo un mensaje corto.", "Скажи, что сейчас пишешь короткое сообщение.", "Powiedz, że piszesz teraz krótką wiadomość.", "Say you're writing a short message now."),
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
            _o("es_o_b1_11", "Сервис", "Quisiera cambiar este producto por otro.", "Попроси обменять товар на другой.", "Poproś o wymianę produktu na inny.", "Ask to exchange this product."),
            _o("es_o_b1_12", "Встреча", "Hemos movido la reunión al viernes.", "Скажи о переносе встречи на пятницу.", "Powiedz o przeniesieniu spotkania na piątek.", "Say the meeting moved to Friday."),
            _o("es_o_b1_13", "Совет", "Deberías revisar las condiciones del contrato.", "Посоветуй проверить условия договора.", "Doradź sprawdzenie warunków umowy.", "Advise checking the contract terms."),
            _o("es_o_b1_14", "Жильё", "El alquiler incluye todos los gastos.", "Скажи, что аренда включает все расходы.", "Powiedz, że czynsz obejmuje wszystkie opłaty.", "Say rent includes all expenses."),
            _o("es_o_b1_15", "Поездка", "En cuanto llegue te escribo un mensaje.", "Пообещай написать сразу по приезде.", "Obiecaj napisać zaraz po przyjeździe.", "Promise to text as soon as you arrive."),
            _o("es_o_b1_16", "Транспорт", "No creo que el tren llegue hoy.", "Скажи, что сомневаешься в прибытии поезда.", "Powiedz, że wątpisz w przyjazd pociągu.", "Say you doubt the train arrives today."),
            _o("es_o_b1_17", "Совет", "Te recomiendo que visites ese barrio.", "Посоветуй посетить этот район.", "Poleć odwiedzenie tej dzielnicy.", "Recommend visiting that neighbourhood."),
            _o("es_o_b1_18", "Событие", "La reunión es en la sala tres.", "Скажи, что встреча в третьей переговорной.", "Powiedz, że spotkanie jest w sali trzeciej.", "Say the meeting is in room three."),
            _o("es_o_b1_19", "Кафе", "Voy a pedir un café ahora.", "Скажи, что сейчас закажешь кофе.", "Powiedz, że zamówisz teraz kawę.", "Say you're going to order a coffee."),
            _o("es_o_b1_20", "Город", "Quedamos a las seis enfrente del museo.", "Предложи встретиться в шесть напротив музея.", "Zaproponuj spotkanie o szóstej naprzeciw muzeum.", "Suggest meeting at six opposite the museum."),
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
            _o("es_o_b2_11", "Аудит", "Necesitamos una auditoría independiente este trimestre.", "Скажи о необходимости независимого аудита.", "Powiedz o potrzebie niezależnego audytu.", "Say we need an independent audit."),
            _o("es_o_b2_12", "Климат", "Las ciudades invierten en transporte público limpio.", "Скажи об инвестициях в чистый транспорт.", "Powiedz o inwestycjach w czysty transport.", "Say cities invest in clean public transit."),
            _o("es_o_b2_13", "Медиа", "El titular no refleja el contenido real.", "Скажи, что заголовок не отражает суть.", "Powiedz, że nagłówek nie oddaje treści.", "Say the headline misses the real content."),
            _o("es_o_b2_14", "Право", "El usuario puede retirar su consentimiento hoy.", "Скажи, что пользователь может отозвать согласие.", "Powiedz o możliwości cofnięcia zgody.", "Say users can withdraw consent today."),
            _o("es_o_b2_15", "Стратегия", "Si tuviéramos más datos decidiríamos mejor.", "Скажи, что больше данных улучшит решение.", "Powiedz, że więcej danych poprawi decyzję.", "Say more data would improve decisions."),
            _o("es_o_b2_16", "Проверка", "Te envío el borrador para que revises.", "Скажи, что отправляешь черновик на проверку.", "Powiedz, że wysyłasz szkic do sprawdzenia.", "Say you're sending the draft for review."),
            _o("es_o_b2_17", "Правила", "Es imprescindible que todos lean las normas.", "Подчеркни важность чтения правил всеми.", "Podkreśl konieczność przeczytania zasad przez wszystkich.", "Stress everyone must read the rules."),
            _o("es_o_b2_18", "Договор", "Los contratos se firmaron ayer por la tarde.", "Скажи, что договоры подписали вчера днём.", "Powiedz, że umowy podpisano wczoraj po południu.", "Say the contracts were signed yesterday afternoon."),
            _o("es_o_b2_19", "Проект", "A pesar de los retrasos entregamos hoy.", "Скажи, что несмотря на задержки сдаёте сегодня.", "Powiedz, że mimo opóźnień oddajecie dziś.", "Say despite delays you're delivering today."),
            _o("es_o_b2_20", "Погода", "A pesar de la lluvia salimos afuera.", "Скажи, что несмотря на дождь вышли наружу.", "Powiedz, że mimo deszczu wyszliście na zewnątrz.", "Say despite the rain you went outside."),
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
            _o("it_o_a1_11", "Кафе", "Prendo un espresso al banco.", "Закажи эспрессо у стойки.", "Zamów espresso przy barze.", "Order an espresso at the bar."),
            _o("it_o_a1_12", "Город", "La stazione è vicino al centro.", "Скажи, что вокзал рядом с центром.", "Powiedz, że dworzec jest blisko centrum.", "Say the station is near the centre."),
            _o("it_o_a1_13", "Время", "Il museo apre alle dieci.", "Скажи, что музей открывается в десять.", "Powiedz, że muzeum otwiera się o dziesiątej.", "Say the museum opens at ten."),
            _o("it_o_a1_14", "Транспорт", "Vado a Roma in treno.", "Скажи, что едешь в Рим на поезде.", "Powiedz, że jedziesz do Rzymu pociągiem.", "Say you are going to Rome by train."),
            _o("it_o_a1_15", "Покупки", "Quanto costano queste mele fresche?", "Спроси цену этих свежих яблок.", "Zapytaj o cenę tych świeżych jabłek.", "Ask the price of these fresh apples."),
            _o("it_o_a1_16", "Возраст", "Io ho venticinque anni.", "Скажи, что тебе двадцать пять лет.", "Powiedz, że masz dwadzieścia pięć lat.", "Say you are twenty-five years old."),
            _o("it_o_a1_17", "Страна", "Abito in Italia da due anni.", "Скажи, что живёшь в Италии два года.", "Powiedz, że mieszkasz we Włoszech od dwóch lat.", "Say you've lived in Italy for two years."),
            _o("it_o_a1_18", "Город", "Ci sono molti parchi vicino casa.", "Скажи, что рядом с домом много парков.", "Powiedz, że blisko domu jest wiele parków.", "Say there are many parks near home."),
            _o("it_o_a1_19", "Время", "È l’una e mezza adesso.", "Скажи, что сейчас половина второго.", "Powiedz, że jest teraz wpół do drugiej.", "Say it is half past one now."),
            _o("it_o_a1_20", "Учёба", "Lo studente e lo zaino sono qui.", "Скажи, что студент и рюкзак здесь.", "Powiedz, że student i plecak są tutaj.", "Say the student and backpack are here."),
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
            _o("it_o_a2_11", "Рынок", "Prendo un chilo di pomodori maturi.", "Попроси килограмм спелых помидоров.", "Poproś o kilogram dojrzałych pomidorów.", "Ask for a kilo of ripe tomatoes."),
            _o("it_o_a2_12", "Почта", "Vorrei spedire questo pacco con tracciamento.", "Скажи об отправке посылки с трекингом.", "Powiedz o wysyłce paczki ze śledzeniem.", "Ask to send this parcel with tracking."),
            _o("it_o_a2_13", "Погода", "Domani sarà una giornata molto soleggiata.", "Скажи, что завтра будет солнечный день.", "Powiedz, że jutro będzie słoneczny dzień.", "Say tomorrow will be a sunny day."),
            _o("it_o_a2_14", "Здоровье", "Mi serve la ricetta per questo farmaco.", "Скажи, что нужен рецепт на лекарство.", "Powiedz, że potrzebujesz recepty na lek.", "Say you need a prescription for it."),
            _o("it_o_a2_15", "Отдых", "Nel fine settimana andiamo al lago.", "Скажи о поездке на озеро в выходные.", "Powiedz o wyjeździe nad jezioro w weekend.", "Mention going to the lake this weekend."),
            _o("it_o_a2_16", "Здоровье", "Vado dal medico alle quattro.", "Скажи, что идёшь к врачу в четыре.", "Powiedz, że idziesz do lekarza o czwartej.", "Say you're going to the doctor at four."),
            _o("it_o_a2_17", "Дорога", "Io ci metto solo mezz’ora a piedi.", "Скажи, что доходишь пешком за полчаса.", "Powiedz, że idziesz pieszo tylko pół godziny.", "Say it takes you half an hour on foot."),
            _o("it_o_a2_18", "Музей", "Mi piacciono molto i musei di Firenze.", "Скажи, что тебе нравятся музеи Флоренции.", "Powiedz, że bardzo lubisz muzea we Florencji.", "Say you really like Florence's museums."),
            _o("it_o_a2_19", "Сравнение", "Questo percorso è migliore dell’altro.", "Скажи, что этот маршрут лучше другого.", "Powiedz, że ta trasa jest lepsza od drugiej.", "Say this route is better than the other."),
            _o("it_o_a2_20", "Магазин", "Mi scusi dove sono i camerini?", "Спроси, где находятся примерочные.", "Zapytaj, gdzie są przymierzalnie.", "Ask where the fitting rooms are."),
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
            _o("it_o_b1_11", "Встреча", "Le invierò il riepilogo entro domani.", "Пообещай прислать итоги до завтра.", "Obiecaj wysłać podsumowanie do jutra.", "Promise to send the summary by tomorrow."),
            _o("it_o_b1_12", "Сервис", "Il tecnico arriverà martedì mattina presto.", "Скажи, что техник придёт во вторник утром.", "Powiedz, że technik przyjdzie we wtorek rano.", "Say the technician arrives Tuesday morning."),
            _o("it_o_b1_13", "Совет", "Al tuo posto parlerei con il responsabile.", "Посоветуй поговорить с руководителем.", "Doradź rozmowę z kierownikiem.", "Advise speaking with the manager."),
            _o("it_o_b1_14", "Аренда", "Il deposito viene restituito a fine contratto.", "Скажи о возврате залога в конце срока.", "Powiedz o zwrocie kaucji pod koniec umowy.", "Say the deposit is returned at contract end."),
            _o("it_o_b1_15", "Планы", "Se piove restiamo in ufficio oggi.", "Скажи, что в дождь останетесь в офисе.", "Powiedz, że w deszcz zostaniecie w biurze.", "Say if it rains you'll stay in the office."),
            _o("it_o_b1_16", "Привычки", "Prima di uscire controllo sempre le chiavi.", "Скажи, что перед выходом проверяешь ключи.", "Powiedz, że przed wyjściem sprawdzasz klucze.", "Say you always check keys before leaving."),
            _o("it_o_b1_17", "Сомнение", "Non sono sicuro che abbia ricevuto tutto.", "Скажи, что не уверен в получении письма.", "Powiedz, że nie masz pewności co do odbioru.", "Say you're unsure if he received everything."),
            _o("it_o_b1_18", "Встреча", "Avvisami prima che inizi la riunione.", "Попроси предупредить до начала встречи.", "Poproś o sygnał przed rozpoczęciem spotkania.", "Ask to be notified before the meeting starts."),
            _o("it_o_b1_19", "Транспорт", "Il treno sta per partire adesso.", "Скажи, что поезд вот-вот отправится.", "Powiedz, że pociąg zaraz odjedzie.", "Say the train is about to depart now."),
            _o("it_o_b1_20", "Отчёт", "Condivideremo i dati aggiornati nella presentazione.", "Пообещай показать свежие данные на презентации.", "Obiecaj pokazać aktualne dane na prezentacji.", "Promise to share updated data in the slides."),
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
            _o("it_o_b2_11", "Города", "Le piste ciclabili riducono il traffico privato.", "Скажи, что велодорожки снижают трафик.", "Powiedz, że ścieżki rowerowe zmniejszają ruch.", "Say cycle lanes reduce private traffic."),
            _o("it_o_b2_12", "Медиа", "Occorre verificare sempre la fonte primaria.", "Подчеркни проверку первоисточника.", "Podkreśl weryfikację źródła pierwotnego.", "Stress always checking the primary source."),
            _o("it_o_b2_13", "Бюджет", "La riduzione dei costi richiede priorità chiare.", "Скажи, что экономия требует ясных приоритетов.", "Powiedz, że redukcja kosztów wymaga priorytetów.", "Say cost cutting requires clear priorities."),
            _o("it_o_b2_14", "Аналитика", "I risultati vengono pubblicati ogni venerdì.", "Скажи, что итоги публикуют каждую пятницу.", "Powiedz, że wyniki publikuje się w piątki.", "Say results are published every Friday."),
            _o("it_o_b2_15", "Условие", "Se avessimo più tempo faremmo altri test.", "Скажи, что с запасом времени сделали бы тесты.", "Powiedz, że mając więcej czasu, zrobilibyście testy.", "Say with more time you'd run more tests."),
            _o("it_o_b2_16", "Подготовка", "Ti mando i dettagli affinché tu possa prepararti.", "Скажи, что отправляешь детали для подготовки.", "Powiedz, że wysyłasz szczegóły na przygotowanie.", "Say you're sending details so they can prepare."),
            _o("it_o_b2_17", "Безопасность", "È necessario che tutti aggiornino la password.", "Скажи, что всем нужно обновить пароль.", "Powiedz, że wszyscy muszą zaktualizować hasło.", "Say everyone must update their password."),
            _o("it_o_b2_18", "Энергия", "Monitoriamo i consumi in tempo reale.", "Скажи о мониторинге расхода в реальном времени.", "Powiedz o monitorowaniu zużycia na żywo.", "Say you monitor usage in real time."),
            _o("it_o_b2_19", "Событие", "Quando siamo arrivati era già terminata.", "Скажи, что к вашему приезду всё закончилось.", "Powiedz, że po przyjeździe wszystko już się skończyło.", "Say when you arrived it had already ended."),
            _o("it_o_b2_20", "Погода", "Nonostante abbia piovuto molto l’evento è riuscito.", "Скажи, что несмотря на дождь событие удалось.", "Powiedz, że mimo deszczu wydarzenie się udało.", "Say despite heavy rain the event succeeded."),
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
            _o("en_o_a1_11", "Seasons", "It is very cold in winter.", "Скажи, что зимой очень холодно.", "Powiedz, że zimą jest bardzo zimno.", "Say it is very cold in winter."),
            _o("en_o_a1_12", "Cafe", "Could I have some water please?", "Вежливо попроси немного воды.", "Uprzejmie poproś o trochę wody.", "Politely ask for some water."),
            _o("en_o_a1_13", "Time", "The museum opens at ten sharp.", "Скажи, что музей открывается ровно в десять.", "Powiedz, że muzeum otwiera się o dziesiątej.", "Say the museum opens at ten sharp."),
            _o("en_o_a1_14", "City", "There are two parks near home.", "Скажи, что рядом с домом два парка.", "Powiedz, że blisko domu są dwa parki.", "Say there are two parks near home."),
            _o("en_o_a1_15", "Work", "She goes to work by bus.", "Скажи, что она ездит на работу автобусом.", "Powiedz, że ona jeździ do pracy autobusem.", "Say she goes to work by bus."),
            _o("en_o_a1_16", "Family", "There are three children in the garden.", "Скажи, что в саду трое детей.", "Powiedz, że w ogrodzie jest troje dzieci.", "Say there are three children in the garden."),
            _o("en_o_a1_17", "Languages", "She can speak English and Polish.", "Скажи, что она говорит по-английски и по-польски.", "Powiedz, że mówi po angielsku i polsku.", "Say she can speak English and Polish."),
            _o("en_o_a1_18", "Shopping", "How much are these blue shoes?", "Спроси, сколько стоят эти синие туфли.", "Zapytaj, ile kosztują te niebieskie buty.", "Ask how much these blue shoes cost."),
            _o("en_o_a1_19", "Clothes", "Can I try on this coat?", "Спроси, можно ли примерить это пальто.", "Zapytaj, czy możesz przymierzyć ten płaszcz.", "Ask to try on this coat."),
            _o("en_o_a1_20", "Weather", "Look, it is raining right now!", "Скажи, что прямо сейчас идёт дождь.", "Powiedz, że właśnie teraz pada deszcz.", "Say it is raining right now."),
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
            _o("en_o_a2_11", "Chores", "I will vacuum the kitchen floor tonight.", "Скажи, что пропылесосишь кухню вечером.", "Powiedz, że odkurzysz kuchnię wieczorem.", "Say you'll vacuum the kitchen tonight."),
            _o("en_o_a2_12", "Travel", "We booked a hotel near the station.", "Скажи о брони отеля рядом с вокзалом.", "Powiedz o rezerwacji hotelu blisko dworca.", "Say you booked a hotel near the station."),
            _o("en_o_a2_13", "Plans", "We are meeting our colleagues at six.", "Скажи о встрече с коллегами в шесть.", "Powiedz o spotkaniu ze współpracownikami o szóstej.", "Say you're meeting colleagues at six."),
            _o("en_o_a2_14", "Rules", "You must wear a helmet while cycling.", "Напомни про шлем при езде на велосипеде.", "Przypomnij o kasku podczas jazdy rowerem.", "Remind about wearing a helmet cycling."),
            _o("en_o_a2_15", "Weather", "This route is quieter than the highway.", "Скажи, что этот маршрут тише шоссе.", "Powiedz, że ta trasa jest cichsza niż autostrada.", "Say this route is quieter than the highway."),
            _o("en_o_a2_16", "Food", "We don’t have any milk left.", "Скажи, что молока больше не осталось.", "Powiedz, że nie zostało nam już mleka.", "Say we don't have any milk left."),
            _o("en_o_a2_17", "Skills", "She speaks English very well indeed.", "Скажи, что она действительно хорошо говорит по-английски.", "Powiedz, że mówi po angielsku bardzo dobrze.", "Say she speaks English very well."),
            _o("en_o_a2_18", "Travel", "We arrived in London at midnight.", "Скажи, что вы прибыли в Лондон в полночь.", "Powiedz, że dotarliście do Londynu o północy.", "Say you arrived in London at midnight."),
            _o("en_o_a2_19", "Library", "I would like to register for a card.", "Попроси оформить читательский билет.", "Poproś o wyrobienie karty bibliotecznej.", "Ask to register for a library card."),
            _o("en_o_a2_20", "Cafe", "This coffee is hot enough to drink.", "Скажи, что кофе достаточно горячий.", "Powiedz, że ta kawa jest wystarczająco gorąca.", "Say this coffee is hot enough to drink."),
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
            _o("en_o_b1_11", "Travel", "Let’s confirm our return tickets before Friday.", "Предложи подтвердить обратные билеты до пятницы.", "Zaproponuj potwierdzenie biletów przed piątkiem.", "Suggest confirming return tickets by Friday."),
            _o("en_o_b1_12", "Projects", "They have worked here for three years.", "Скажи, что они работают здесь три года.", "Powiedz, że pracują tu od trzech lat.", "Say they have worked here three years."),
            _o("en_o_b1_13", "Events", "If it rains we will meet indoors.", "Скажи, что в дождь встретитесь внутри.", "Powiedz, że w deszcz spotkacie się w środku.", "Say if it rains you'll meet indoors."),
            _o("en_o_b1_14", "Operations", "All packages are checked at reception.", "Скажи, что все посылки проверяют на ресепшене.", "Powiedz, że paczki są sprawdzane w recepcji.", "Say all packages are checked at reception."),
            _o("en_o_b1_15", "Support", "Thank you for sending the detailed feedback.", "Поблагодари за подробный отзыв.", "Podziękuj za przesłanie szczegółowej opinii.", "Thank for sending detailed feedback."),
            _o("en_o_b1_16", "Home", "I have lived in Warsaw since 2021.", "Скажи, что живёшь в Варшаве с 2021 года.", "Powiedz, że mieszkasz w Warszawie od 2021 roku.", "Say you've lived in Warsaw since 2021."),
            _o("en_o_b1_17", "Plans", "I look forward to meeting you next week.", "Скажи, что ждёшь встречи на следующей неделе.", "Powiedz, że cieszysz się na spotkanie za tydzień.", "Say you look forward to meeting next week."),
            _o("en_o_b1_18", "Rent", "Are utility bills included in the rent?", "Спроси, включены ли коммунальные услуги в аренду.", "Zapytaj, czy rachunki są wliczone w czynsz.", "Ask if utility bills are included in rent."),
            _o("en_o_b1_19", "Events", "There were fewer people at the seminar.", "Скажи, что на семинаре было меньше людей.", "Powiedz, że na seminarium było mniej osób.", "Say there were fewer people at the seminar."),
            _o("en_o_b1_20", "City", "She asked where the nearest station was.", "Скажи, что она спросила, где ближайший вокзал.", "Powiedz, że zapytała o najbliższą stację.", "Say she asked where the nearest station was."),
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
            _o("en_o_b2_11", "Security", "Access keys must be rotated regularly.", "Скажи о регулярной ротации ключей доступа.", "Powiedz o regularnej rotacji kluczy dostępu.", "Say access keys must be rotated regularly."),
            _o("en_o_b2_12", "Governance", "Compliance policies must be reviewed annually.", "Скажи о ежегодном пересмотре правил.", "Powiedz o corocznym przeglądzie zasad.", "Say compliance policies need annual review."),
            _o("en_o_b2_13", "Testing", "If we tested earlier we would catch bugs.", "Скажи, что ранние тесты ловили бы баги.", "Powiedz, że wczesne testy wyłapałyby błędy.", "Say earlier testing would catch bugs."),
            _o("en_o_b2_14", "Delivery", "Not only did we meet deadlines we cut costs.", "Скажи, что уложились в срок и снизили затраты.", "Powiedz o dotrzymaniu terminu i cięciu kosztów.", "Say you met deadlines and cut costs."),
            _o("en_o_b2_15", "Policy", "Human oversight must remain mandatory here.", "Подчеркни обязательность контроля человека.", "Podkreśl obowiązkowy nadzór człowieka.", "Stress human oversight must remain mandatory."),
            _o("en_o_b2_16", "Delivery", "By Friday we will have finished migration.", "Скажи, что к пятнице завершите миграцию.", "Powiedz, że do piątku zakończycie migrację.", "Say by Friday you'll have finished migration."),
            _o("en_o_b2_17", "Roadmap", "We should defer secondary features until Q2.", "Предложи перенести второстепенные функции на Q2.", "Zaproponuj przesunięcie drugorzędnych funkcji na Q2.", "Suggest deferring secondary features until Q2."),
            _o("en_o_b2_18", "Review", "The report needs to be reviewed first.", "Скажи, что отчёт сначала нужно проверить.", "Powiedz, że raport wymaga wcześniejszej weryfikacji.", "Say the report needs to be reviewed first."),
            _o("en_o_b2_19", "Team", "I am used to working late before releases.", "Скажи, что привык работать допоздна перед релизом.", "Powiedz, że przywykłeś do pracy po godzinach przed wydaniem.", "Say you're used to working late before releases."),
            _o("en_o_b2_20", "Incidents", "Hardly had I sat down when it rang.", "Скажи: едва я сел, как зазвонил телефон.", "Powiedz: ledwo usiadłem, a zadzwonił telefon.", "Say hardly had you sat down when it rang."),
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
        q_ids = list(dict.fromkeys(qid for qid in request.POST.getlist("question_ids") if qid in by_id))[:10]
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
        record_drill_completion(request, study_lang, f"drill-order-{pool_level.lower()}")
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
        "fallback_notice": drill_fallback_notice(level, pool_level, ui_lang),
        "levels": levels,
        "questions": rendered_questions,
        "results": results,
        "score": score,
        "total": len(questions),
        "practice_url": reverse("practice-hub"),
        "navigation_section_override": "practice",
    })
