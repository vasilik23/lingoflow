"""Interactive A1-B2 active phrase-translation trainer across all four web courses."""
from dataclasses import dataclass
import random
import re
import unicodedata

from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.practice_drills import _selected_level, drill_copy, drill_fallback_notice, record_drill_completion
from polskiflow.study_mode import active_web_code


@dataclass(frozen=True)
class TranslateItem:
    id: str
    tag: str
    prompt: dict[str, str]
    answers: tuple[str, ...]
    hint: str


def _t(tid, tag, ru, pl, en, answers, hint=""):
    return TranslateItem(tid, tag, {"ru": ru, "pl": pl, "en": en}, answers, hint or answers[0])


def _normalize(text: str) -> str:
    folded = "".join(
        ch for ch in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(ch)
    )
    cleaned = re.sub(r"[^\w\s]", " ", folded, flags=re.UNICODE)
    return " ".join(cleaned.split())


TRANSLATE_BANK: dict[str, dict[str, tuple[TranslateItem, ...]]] = {
    "pl": {
        "A1": (
            _t("pl_t_a1_1", "Кафе", "Кофе с молоком, пожалуйста.", "Kawę z mlekiem, proszę.", "A coffee with milk, please.", ("Poproszę kawę z mlekiem.", "Kawę z mlekiem, proszę.")),
            _t("pl_t_a1_2", "Магазин", "Можно оплатить картой?", "Czy mogę zapłacić kartą?", "Can I pay by card?", ("Czy mogę zapłacić kartą?", "Mogę zapłacić kartą?")),
            _t("pl_t_a1_3", "Знакомство", "Меня зовут Анна.", "Mam na imię Anna.", "My name is Anna.", ("Mam na imię Anna.", "Nazywam się Anna.")),
            _t("pl_t_a1_4", "Вокзал", "Один билет до Кракова, пожалуйста.", "Poproszę bilet do Krakowa.", "One ticket to Krakow, please.", ("Poproszę bilet do Krakowa.", "Jeden bilet do Krakowa, proszę.")),
            _t("pl_t_a1_5", "Город", "Где находится аптека?", "Gdzie jest apteka?", "Where is the pharmacy?", ("Gdzie jest apteka?", "Przepraszam, gdzie jest apteka?")),
            _t("pl_t_a1_6", "Время", "Который сейчас час?", "Która jest godzina?", "What time is it?", ("Która jest godzina?", "Która godzina?")),
            _t("pl_t_a1_7", "Погода", "На улице холодно.", "Na zewnątrz jest zimno.", "It is cold outside.", ("Na zewnątrz jest zimno.", "Jest zimno.")),
            _t("pl_t_a1_8", "Еда", "Стакан воды, пожалуйста.", "Poproszę szklankę wody.", "A glass of water, please.", ("Poproszę szklankę wody.", "Szklankę wody, proszę.")),
            _t("pl_t_a1_9", "Режим", "Я встаю в семь утра.", "Wstaję o siódmej rano.", "I get up at seven in the morning.", ("Wstaję o siódmej rano.", "Wstaję o siódmej.")),
            _t("pl_t_a1_10", "Покупки", "Сколько это стоит?", "Ile to kosztuje?", "How much does this cost?", ("Ile to kosztuje?",)),
            _t("pl_t_a1_11", "Время", "Который сейчас час?", "Która jest teraz godzina?", "What time is it now?", ("Która jest godzina?", "Która jest teraz godzina?")),
            _t("pl_t_a1_12", "Транспорт", "Где находится вокзал?", "Gdzie jest dworzec?", "Where is the station?", ("Gdzie jest dworzec?", "Gdzie znajduje się dworzec?")),
            _t("pl_t_a1_13", "Знакомство", "Я учу польский язык.", "Uczę się języka polskiego.", "I am learning Polish.", ("Uczę się polskiego.", "Uczę się języka polskiego.")),
            _t("pl_t_a1_14", "Кафе", "Счёт, пожалуйста.", "Poproszę o rachunek.", "The bill, please.", ("Poproszę o rachunek.", "Rachunek, proszę.")),
            _t("pl_t_a1_15", "Дом", "Я живу в центре.", "Mieszkam w centrum.", "I live in the centre.", ("Mieszkam w centrum.",)),
            _t("pl_t_a1_16", "Кафе", "Я пью чай с лимоном.", "Piję herbatę z cytryną.", "I drink tea with lemon.", ("Piję herbatę z cytryną.",)),
            _t("pl_t_a1_17", "Покупки", "Я покупаю три свежие булки.", "Kupuję trzy świeże bułki.", "I am buying three fresh rolls.", ("Kupuję trzy świeże bułki.",)),
            _t("pl_t_a1_18", "Учёба", "Книга лежит на столе.", "Książka leży na stole.", "The book is on the table.", ("Książka leży na stole.",)),
            _t("pl_t_a1_19", "Семья", "Моя сестра работает в банке.", "Moja siostra pracuje w banku.", "My sister works at a bank.", ("Moja siostra pracuje w banku.",)),
            _t("pl_t_a1_20", "Помощь", "У вас есть свободная минута?", "Czy ma Pan wolną chwilę?", "Do you have a free minute?", ("Czy ma Pan chwilę?", "Czy ma Pan wolną chwilę?")),
        ),
        "A2": (
            _t("pl_t_a2_1", "Отель", "У меня есть бронь.", "Mam rezerwację.", "I have a reservation.", ("Mam rezerwację.", "Zarezerwowałem pokój.")),
            _t("pl_t_a2_2", "Ресторан", "Счёт, пожалуйста.", "Poproszę rachunek.", "The bill, please.", ("Poproszę rachunek.", "Rachunek, proszę.")),
            _t("pl_t_a2_3", "Врач", "У меня болит голова.", "Boli mnie głowa.", "I have a headache.", ("Boli mnie głowa.",)),
            _t("pl_t_a2_4", "Погода", "Сегодня солнечно и тепло.", "Dziś jest słonecznie i ciepło.", "Today is sunny and warm.", ("Dziś jest słonecznie i ciepło.", "Dzisiaj jest słonecznie i ciepło.")),
            _t("pl_t_a2_5", "Почта", "Я хочу отправить посылку.", "Chcę wysłać paczkę.", "I want to send a parcel.", ("Chcę wysłać paczkę.", "Chciałbym wysłać paczkę.")),
            _t("pl_t_a2_6", "Выходные", "Вчера я ходил в кино.", "Wczoraj poszedłem do kina.", "Yesterday I went to the cinema.", ("Wczoraj poszedłem do kina.", "Wczoraj poszłam do kina.")),
            _t("pl_t_a2_7", "Транспорт", "Поезд опоздал на десять минут.", "Pociąg spóźnił się o dziesięć minut.", "The train was ten minutes late.", ("Pociąg spóźnił się o dziesięć minut.", "Pociąg spóźnił się dziesięć minut.")),
            _t("pl_t_a2_8", "Квартира", "Мы ищем тихую квартиру.", "Szukamy cichego mieszkania.", "We are looking for a quiet flat.", ("Szukamy cichego mieszkania.",)),
            _t("pl_t_a2_9", "Музей", "Где находится вход?", "Gdzie jest wejście?", "Where is the entrance?", ("Gdzie jest wejście?",)),
            _t("pl_t_a2_10", "Приглашение", "Встретимся в шесть.", "Spotkajmy się o szóstej.", "Let's meet at six.", ("Spotkajmy się o szóstej.", "Spotkamy się o szóstej.")),
            _t("pl_t_a2_11", "Погода", "Сегодня идёт сильный дождь.", "Dzisiaj pada mocny deszcz.", "It is raining heavily today.", ("Dzisiaj pada mocny deszcz.", "Dziś mocno pada deszcz.")),
            _t("pl_t_a2_12", "Здоровье", "Мне нужно записаться к врачу.", "Muszę umówić się do lekarza.", "I need to book a doctor's appointment.", ("Muszę umówić się do lekarza.", "Muszę zapisać się do lekarza.")),
            _t("pl_t_a2_13", "Поездка", "Когда отправляется поезд?", "Kiedy odjeżdża pociąg?", "When does the train depart?", ("Kiedy odjeżdża pociąg?",)),
            _t("pl_t_a2_14", "Работа", "Я отправлю письмо завтра утром.", "Wyślę wiadomość jutro rano.", "I will send the message tomorrow morning.", ("Wyślę wiadomość jutro rano.", "Wyślę maila jutro rano.")),
            _t("pl_t_a2_15", "Выходные", "Вчера мы были в музее.", "Wczoraj byliśmy w muzeum.", "Yesterday we were at the museum.", ("Wczoraj byliśmy w muzeum.",)),
            _t("pl_t_a2_16", "Дом", "Мы живём на втором этаже.", "Mieszkamy na drugim piętrze.", "We live on the second floor.", ("Mieszkamy na drugim piętrze.",)),
            _t("pl_t_a2_17", "Время", "Я вернусь через полчаса.", "Wrócę za pół godziny.", "I will be back in half an hour.", ("Wrócę za pół godziny.",)),
            _t("pl_t_a2_18", "Покупки", "В холодильнике нет молока.", "W lodówce nie ma mleka.", "There is no milk in the fridge.", ("W lodówce nie ma mleka.",)),
            _t("pl_t_a2_19", "Транспорт", "Я езжу в офис пешком.", "Chodzę do biura pieszo.", "I walk to the office.", ("Chodzę do biura pieszo.",)),
            _t("pl_t_a2_20", "Приглашение", "Я помогу тебе с этим.", "Pomogę ci z tym.", "I will help you with this.", ("Pomogę ci z tym.",)),
        ),
        "B1": (
            _t("pl_t_b1_1", "Работа", "Мы переходим на гибридный график.", "Przechodzimy na pracę hybrydową.", "We are switching to hybrid work.", ("Przechodzimy na pracę hybrydową.", "Przechodzimy na tryb hybrydowy.")),
            _t("pl_t_b1_2", "Договор", "Когда возвращается залог?", "Kiedy zwracana jest kaucja?", "When is the deposit returned?", ("Kiedy zwracana jest kaucja?", "Kiedy oddają kaucję?")),
            _t("pl_t_b1_3", "Жалоба", "Я хочу запросить возврат средств.", "Chciałbym poprosić o zwrot kosztów.", "I would like to request a refund.", ("Chciałbym poprosić o zwrot kosztów.", "Proszę o zwrot pieniędzy.")),
            _t("pl_t_b1_4", "Команда", "Спасибо за раннюю отправку повестки.", "Dziękuję za wcześniejsze przesłanie agendy.", "Thank you for sharing the agenda early.", ("Dziękuję za wcześniejsze przesłanie agendy.", "Dzięki za przesłanie agendy.")),
            _t("pl_t_b1_5", "Условие", "Если у меня будет время, я приду.", "Jeśli będę mieć czas, przyjdę.", "If I have time, I will come.", ("Jeśli będę mieć czas, przyjdę.", "Jeśli będę miał czas, przyjdę.")),
            _t("pl_t_b1_6", "Планы", "Мы должны подтвердить дату встречи.", "Powinniśmy potwierdzić termin spotkania.", "We should confirm the meeting date.", ("Powinniśmy potwierdzić termin spotkania.", "Musimy potwierdzić termin spotkania.")),
            _t("pl_t_b1_7", "Сервис", "Я отправил все документы.", "Wysłałem wszystkie dokumenty.", "I sent all the documents.", ("Wysłałem wszystkie dokumenty.", "Wysłałam wszystkie dokumenty.")),
            _t("pl_t_b1_8", "Финансы", "Могу ли я изменить тариф?", "Czy mogę zmienić plan?", "Can I change my plan?", ("Czy mogę zmienić plan?", "Czy mogę zmienić taryfę?")),
            _t("pl_t_b1_9", "Опыт", "Я работаю здесь два года.", "Pracuję tu od dwóch lat.", "I have been working here for two years.", ("Pracuję tu od dwóch lat.", "Pracuję tutaj od dwóch lat.")),
            _t("pl_t_b1_10", "Совет", "На твоём месте я бы проверил договор.", "Na twoim miejscu sprawdziłbym umowę.", "In your place, I would check the contract.", ("Na twoim miejscu sprawdziłbym umowę.", "Na twoim miejscu sprawdziłabym umowę.")),
            _t("pl_t_b1_11", "Опыт", "Я работаю здесь уже три года.", "Pracuję tu już od trzech lat.", "I have been working here for three years.", ("Pracuję tu już od trzech lat.", "Pracuję tutaj od trzech lat.")),
            _t("pl_t_b1_12", "Планы", "Если успеем, зайдём на выставку.", "Jeśli zdążymy, pójdziemy na wystawę.", "If we have time, we will visit the exhibition.", ("Jeśli zdążymy, pójdziemy na wystawę.",)),
            _t("pl_t_b1_13", "Сервис", "Мы получили подтверждение оплаты.", "Otrzymaliśmy potwierdzenie płatności.", "We received the payment confirmation.", ("Otrzymaliśmy potwierdzenie płatności.", "Dostaliśmy potwierdzenie płatności.")),
            _t("pl_t_b1_14", "Обсуждение", "Эта идея кажется очень практичной.", "Ten pomysł wydaje się bardzo praktyczny.", "This idea seems very practical.", ("Ten pomysł wydaje się bardzo praktyczny.",)),
            _t("pl_t_b1_15", "Удалёнка", "Нам важно согласовать график заранее.", "Ważne jest, aby wcześniej ustalić harmonogram.", "It is important to agree on the schedule in advance.", ("Musimy wcześniej ustalić harmonogram.", "Ważne jest, aby wcześniej ustalić harmonogram.")),
            _t("pl_t_b1_16", "Город", "Я ищу хороший ресторан в центре.", "Szukam dobrej restauracji w centrum.", "I am looking for a good restaurant downtown.", ("Szukam dobrej restauracji w centrum.",)),
            _t("pl_t_b1_17", "Благодарность", "Спасибо большое за помощь.", "Dziękuję bardzo za pomoc.", "Thank you very much for your help.", ("Dziękuję bardzo za pomoc.",)),
            _t("pl_t_b1_18", "Планы", "Я позвоню, как только вернусь.", "Zadzwonię, jak tylko wrócę.", "I will call as soon as I return.", ("Zadzwonię, jak tylko wrócę.",)),
            _t("pl_t_b1_19", "Сервис", "Отчёт был отправлен вчера.", "Raport został wysłany wczoraj.", "The report was sent yesterday.", ("Raport został wysłany wczoraj.",)),
            _t("pl_t_b1_20", "Погода", "Несмотря на дождь, мы пошли гулять.", "Mimo deszczu poszliśmy na spacer.", "Despite the rain, we went for a walk.", ("Mimo deszczu poszliśmy na spacer.",)),
        ),
        "B2": (
            _t("pl_t_b2_1", "Аудит", "Решение зависит от результатов аудита.", "Decyzja zależy od wyników audytu.", "The decision depends on the audit results.", ("Decyzja zależy od wyników audytu.",)),
            _t("pl_t_b2_2", "Дискуссия", "Несмотря на рост цен, продажи не упали.", "Pomimo wzrostu cen sprzedaż nie spadła.", "Despite rising prices, sales did not drop.", ("Pomimo wzrostu cen sprzedaż nie spadła.", "Mimo wzrostu cen sprzedaż nie spadła.")),
            _t("pl_t_b2_3", "Отчёт", "В отчёте обратили внимание на расходы.", "W raporcie zwrócono uwagę na koszty.", "The report highlighted the costs.", ("W raporcie zwrócono uwagę na koszty.",)),
            _t("pl_t_b2_4", "Медиа", "Стоит отделять факты от мнений.", "Warto oddzielać fakty od opinii.", "It is worth separating facts from opinions.", ("Warto oddzielać fakty od opinii.", "Warto oddzielić fakty od opinii.")),
            _t("pl_t_b2_5", "Право", "Обработка данных требует согласия.", "Przetwarzanie danych wymaga zgody.", "Data processing requires consent.", ("Przetwarzanie danych wymaga zgody.",)),
            _t("pl_t_b2_6", "Бюджет", "Нам нужно сократить лишние расходы.", "Musimy ograniczyć zbędne wydatki.", "We need to cut unnecessary expenses.", ("Musimy ograniczyć zbędne wydatki.", "Trzeba ograniczyć zbędne wydatki.")),
            _t("pl_t_b2_7", "Риски", "Нам нужно оценить риски.", "Musimy ocenić ryzyko.", "We need to assess the risks.", ("Musimy ocenić ryzyko.",)),
            _t("pl_t_b2_8", "Этика ИИ", "Контроль человека необходим.", "Nadzór człowieka jest niezbędny.", "Human oversight is essential.", ("Nadzór człowieka jest niezbędny.",)),
            _t("pl_t_b2_9", "Экология", "Это снижает выбросы.", "To zmniejsza emisje.", "This reduces emissions.", ("To zmniejsza emisje.",)),
            _t("pl_t_b2_10", "Исследования", "Данные подтверждают нашу гипотезу.", "Dane potwierdzają naszą hipotezę.", "The data supports our hypothesis.", ("Dane potwierdzają naszą hipotezę.",)),
            _t("pl_t_b2_11", "Политика", "Новые правила повысят прозрачность.", "Nowe przepisy zwiększą przejrzystość.", "The new rules will increase transparency.", ("Nowe przepisy zwiększą przejrzystość.",)),
            _t("pl_t_b2_12", "Риски", "Необходимо оценить долгосрочные последствия.", "Należy ocenić długoterminowe skutki.", "It is necessary to assess long-term impacts.", ("Należy ocenić długoterminowe skutki.", "Trzeba ocenić długofalowe skutki.")),
            _t("pl_t_b2_13", "Медиа", "Всегда стоит проверять первоисточник.", "Zawsze warto sprawdzać źródło pierwotne.", "It is always worth checking the primary source.", ("Zawsze warto sprawdzać źródło pierwotne.", "Warto zawsze weryfikować źródło.")),
            _t("pl_t_b2_14", "Компромисс", "Мы достигли взаимовыгодного соглашения.", "Osiągnęliśmy obustronnie korzystne porozumienie.", "We reached a mutually beneficial agreement.", ("Osiągnęliśmy obustronnie korzystne porozumienie.",)),
            _t("pl_t_b2_15", "Управление", "Ответственность должна быть чётко распределена.", "Odpowiedzialność powinna być jasno określona.", "Responsibility should be clearly defined.", ("Odpowiedzialność powinna być jasno określona.",)),
            _t("pl_t_b2_16", "Документы", "Нам не хватает двух документов.", "Brakuje nam dwóch dokumentów.", "We are missing two documents.", ("Brakuje nam dwóch dokumentów.",)),
            _t("pl_t_b2_17", "Логистика", "Дорога была закрыта из-за ливней.", "Droga była zamknięta z powodu ulew.", "The road was closed due to heavy rain.", ("Droga była zamknięta z powodu ulewnych deszczów.", "Droga była zamknięta z powodu ulew.")),
            _t("pl_t_b2_18", "Сервис", "Заявки рассматриваются по очереди.", "Wnioski są rozpatrywane po kolei.", "Applications are reviewed in order.", ("Wnioski są rozpatrywane w kolejności zgłoszeń.", "Wnioski są rozpatrywane po kolei.")),
            _t("pl_t_b2_19", "Обучение", "Чем больше тренируемся, тем увереннее говорим.", "Im więcej ćwiczymy, tym pewniej mówimy.", "The more we practise, the more confidently we speak.", ("Im więcej ćwiczymy, tym pewniej mówimy.",)),
            _t("pl_t_b2_20", "Правила", "Ни в коем случае нельзя об этом забывать.", "W żadnym wypadku nie wolno o tym zapomnieć.", "Under no circumstances should we forget this.", ("W żadnym wypadku nie wolno o tym zapomnieć.",)),
        ),
        "C1": (
            _t("pl_t_c1_1", "Анализ", "Решение приняли на основании анализа рисков.", "Decyzję podjęto w oparciu o analizę ryzyka.", "The decision was made based on a risk analysis.", ("Decyzję podjęto w oparciu o analizę ryzyka.", "Decyzję podjęto na podstawie analizy ryzyka.")),
            _t("pl_t_c1_2", "Мнение", "Не думаю, чтобы эта мера решила проблему.", "Nie sądzę, żeby ten środek rozwiązał problem.", "I do not think this measure would solve the problem.", ("Nie sądzę, żeby ten środek rozwiązał problem.", "Nie sądzę, aby ten środek rozwiązał problem.")),
            _t("pl_t_c1_3", "Предупреждение", "Эксперты предостерегают от поспешных выводов.", "Eksperci przestrzegają przed pochopnymi wnioskami.", "Experts warn against hasty conclusions.", ("Eksperci przestrzegają przed pochopnymi wnioskami.", "Eksperci ostrzegają przed pochopnymi wnioskami.")),
            _t("pl_t_c1_4", "Компромисс", "Несмотря на сложность, удалось достичь компромисса.", "Mimo złożoności udało się wypracować kompromis.", "Despite the complexity, a compromise was reached.", ("Mimo złożoności udało się wypracować kompromis.", "Pomimo złożoności udało się osiągnąć kompromis.")),
            _t("pl_t_c1_5", "Энергетика", "Интерес к возобновляемым источникам постоянно растёт.", "Zainteresowanie źródłami odnawialnymi stale rośnie.", "Interest in renewable sources is steadily growing.", ("Zainteresowanie źródłami odnawialnymi stale rośnie.",)),
            _t("pl_t_c1_6", "Процедура", "Проверив приложения, он подал заявку.", "Sprawdziwszy załączniki, złożył wniosek.", "Having checked the attachments, he submitted the application.", ("Sprawdziwszy załączniki, złożył wniosek.",)),
            _t("pl_t_c1_7", "Условие", "Если бы не смена правил, мы бы успели.", "Gdyby nie zmiana przepisów, zdążylibyśmy.", "If not for the rule change, we would have made it.", ("Gdyby nie zmiana przepisów, zdążylibyśmy.",)),
            _t("pl_t_c1_8", "Безопасность", "В сообщении напомнили об обновлении паролей.", "W komunikacie przypomniano o aktualizacji haseł.", "The notice reminded everyone to update passwords.", ("W komunikacie przypomniano o aktualizacji haseł.",)),
        ),
        "C2": (
            _t("pl_t_c2_1", "Право", "Ввиду отсутствия доказательств дело прекратили.", "Wobec braku dowodów postępowanie umorzono.", "Given the lack of evidence, proceedings were discontinued.", ("Wobec braku dowodów postępowanie umorzono.", "Wobec braku dowodów sprawę umorzono.")),
            _t("pl_t_c2_2", "Дискуссия", "Я вовсе не утверждаю, что модель безупречна.", "Nie twierdzę bynajmniej, że model jest bezbłędny.", "I am not claiming at all that the model is flawless.", ("Nie twierdzę bynajmniej, że model jest bezbłędny.", "Bynajmniej nie twierdzę, że model jest bezbłędny.")),
            _t("pl_t_c2_3", "Регламент", "Новая норма согласуется с европейской директивой.", "Nowa regulacja jest spójna z dyrektywą europejską.", "The new regulation is consistent with the European directive.", ("Nowa regulacja jest spójna z dyrektywą europejską.", "Nowa norma jest spójna z dyrektywą europejską.")),
            _t("pl_t_c2_4", "Полемика", "Предложение встретило решительное возражение.", "Propozycja spotkała się ze stanowczym sprzeciwem.", "The proposal met with firm opposition.", ("Propozycja spotkała się ze stanowczym sprzeciwem.",)),
            _t("pl_t_c2_5", "Отчёт", "Решение оказалось эффективным, хотя и затратным.", "Rozwiązanie okazało się skuteczne, aczkolwiek kosztowne.", "The solution proved effective, albeit costly.", ("Rozwiązanie okazało się skuteczne, aczkolwiek kosztowne.",)),
            _t("pl_t_c2_6", "Наука", "Как автор, так и рецензенты пришли к схожим выводам.", "Zarówno autor, jak i recenzenci doszli do zbieżnych wniosków.", "Both the author and reviewers reached converging conclusions.", ("Zarówno autor, jak i recenzenci doszli do zbieżnych wniosków.", "Zarówno autor, jak i recenzenci przedstawili zbieżne wnioski.")),
            _t("pl_t_c2_7", "Гранты", "Это критерий, выполнение которого обязательно.", "To kryterium, którego spełnienie jest obowiązkowe.", "This is a criterion whose fulfilment is mandatory.", ("To kryterium, którego spełnienie jest obowiązkowe.", "To jest kryterium, którego spełnienie jest obowiązkowe.")),
            _t("pl_t_c2_8", "Аналитика", "Стоит избегать чрезмерного упрощения сложных явлений.", "Warto unikać nadmiernego upraszczania złożonych zjawisk.", "It is worth avoiding oversimplification of complex phenomena.", ("Warto unikać nadmiernego upraszczania złożonych zjawisk.",)),
        ),
    },
    "es": {
        "A1": (
            _t("es_t_a1_1", "Кафе", "Кофе с молоком, пожалуйста.", "Kawę z mlekiem, proszę.", "A coffee with milk, please.", ("Un café con leche, por favor.", "Quiero un café con leche, por favor.")),
            _t("es_t_a1_2", "Магазин", "Можно оплатить картой?", "Czy mogę zapłacić kartą?", "Can I pay by card?", ("¿Puedo pagar con tarjeta?", "Puedo pagar con tarjeta?")),
            _t("es_t_a1_3", "Знакомство", "Меня зовут Карлос.", "Mam na imię Carlos.", "My name is Carlos.", ("Me llamo Carlos.",)),
            _t("es_t_a1_4", "Город", "Где находится вокзал?", "Gdzie jest dworzec?", "Where is the station?", ("¿Dónde está la estación?", "Dónde está la estación?")),
            _t("es_t_a1_5", "Отель", "У меня есть бронь.", "Mam rezerwację.", "I have a reservation.", ("Tengo una reserva.",)),
            _t("es_t_a1_6", "Учёба", "Я учу испанский каждый день.", "Uczę się hiszpańskiego codziennie.", "I study Spanish every day.", ("Estudio español todos los días.", "Yo estudio español todos los días.")),
            _t("es_t_a1_7", "Погода", "Сегодня солнечно и тепло.", "Dziś jest słonecznie i ciepło.", "Today it is sunny and warm.", ("Hoy hace sol y calor.", "Hace sol y calor hoy.")),
            _t("es_t_a1_8", "Еда", "Стакан воды, пожалуйста.", "Szklankę wody, proszę.", "A glass of water, please.", ("Un vaso de agua, por favor.",)),
            _t("es_t_a1_9", "Работа", "Я езжу на работу на метро.", "Jeżdżę do pracy metrem.", "I go to work by metro.", ("Voy al trabajo en metro.",)),
            _t("es_t_a1_10", "Дом", "Квартира светлая и тихая.", "Mieszkanie jest jasne i ciche.", "The flat is bright and quiet.", ("El piso es luminoso y tranquilo.",)),
            _t("es_t_a1_11", "Кафе", "Кофе с молоком, пожалуйста.", "Kawę z mlekiem, proszę.", "A coffee with milk, please.", ("Un café con leche, por favor.",)),
            _t("es_t_a1_12", "Город", "Где находится метро?", "Gdzie jest metro?", "Where is the metro?", ("¿Dónde está el metro?", "Dónde está el metro")),
            _t("es_t_a1_13", "Время", "Сейчас три часа дня.", "Jest trzecia po południu.", "It is three in the afternoon.", ("Son las tres de la tarde.",)),
            _t("es_t_a1_14", "Покупки", "Сколько стоят эти яблоки?", "Ile kosztują te jabłka?", "How much are these apples?", ("¿Cuánto cuestan estas manzanas?",)),
            _t("es_t_a1_15", "Знакомство", "Я говорю немного по-испански.", "Mówię trochę po hiszpańsku.", "I speak a little Spanish.", ("Hablo un poco de español.",)),
            _t("es_t_a1_16", "Время", "Урок начинается в три часа.", "Lekcja zaczyna się o trzeciej.", "The class starts at three o'clock.", ("La clase empieza a las tres.",)),
            _t("es_t_a1_17", "Еда", "Я очень голоден сейчас.", "Jestem teraz bardzo głodny.", "I am very hungry right now.", ("Tengo mucha hambre ahora.",)),
            _t("es_t_a1_18", "Покупки", "Я иду в супермаркет.", "Idę do supermarketu.", "I am going to the supermarket.", ("Voy al supermercado.",)),
            _t("es_t_a1_19", "Книги", "Мне нравится эта синяя книга.", "Podoba mi się ta niebieska książka.", "I like this blue book.", ("Me gusta este libro azul.",)),
            _t("es_t_a1_20", "Утро", "Я встаю в семь утра.", "Wstaję o siódmej rano.", "I get up at seven in the morning.", ("Me levanto a las siete de la mañana.", "Me levanto a las siete.")),
        ),
        "A2": (
            _t("es_t_a2_1", "Ресторан", "Счёт, пожалуйста.", "Poproszę rachunek.", "The bill, please.", ("La cuenta, por favor.",)),
            _t("es_t_a2_2", "Выходные", "Вчера мы ходили в музей.", "Wczoraj poszliśmy do muzeum.", "Yesterday we went to the museum.", ("Ayer fuimos al museo.",)),
            _t("es_t_a2_3", "Врач", "У меня болит горло.", "Boli mnie gardło.", "I have a sore throat.", ("Me duele la garganta.",)),
            _t("es_t_a2_4", "Транспорт", "Поезд отправляется в восемь.", "Pociąg odjeżdża o ósmej.", "The train leaves at eight.", ("El tren sale a las ocho.",)),
            _t("es_t_a2_5", "Режим", "Обычно я встаю в семь.", "Zwykle wstaję o siódmej.", "I usually get up at seven.", ("Normalmente me levanto a las siete.", "Me levanto a las siete.")),
            _t("es_t_a2_6", "Покупки", "Сколько это стоит?", "Ile to kosztuje?", "How much does this cost?", ("¿Cuánto cuesta esto?", "¿Cuánto cuesta?")),
            _t("es_t_a2_7", "Отель", "Во сколько завтрак?", "O której jest śniadanie?", "What time is breakfast?", ("¿A qué hora es el desayuno?",)),
            _t("es_t_a2_8", "Почта", "Я хочу отправить посылку.", "Chcę wysłać paczkę.", "I want to send a parcel.", ("Quiero enviar un paquete.",)),
            _t("es_t_a2_9", "Приглашение", "Встретимся в шесть.", "Spotkajmy się o szóstej.", "Let's meet at six.", ("Nos vemos a las seis.",)),
            _t("es_t_a2_10", "Аптека", "У меня болит голова.", "Boli mnie głowa.", "I have a headache.", ("Me duele la cabeza.",)),
            _t("es_t_a2_11", "Поездка", "Поезд прибывает на вторую платформу.", "Pociąg przyjeżdża na peron drugi.", "The train arrives at platform two.", ("El tren llega al andén dos.",)),
            _t("es_t_a2_12", "Ресторан", "Мы заказали столик на двоих.", "Zarezerwowaliśmy stolik dla dwojga.", "We booked a table for two.", ("Reservamos una mesa para dos.", "Hemos reservado una mesa para dos.")),
            _t("es_t_a2_13", "Погода", "Завтра будет солнечно.", "Jutro będzie słonecznie.", "Tomorrow it will be sunny.", ("Mañana hará sol.", "Mañana va a hacer sol.")),
            _t("es_t_a2_14", "Работа", "Я звоню по поводу объявления.", "Dzwonię w sprawie ogłoszenia.", "I am calling about the listing.", ("Llamo por el anuncio.",)),
            _t("es_t_a2_15", "Выходные", "В субботу я ходил в кино.", "W sobotę poszedłem do kina.", "On Saturday I went to the cinema.", ("El sábado fui al cine.",)),
            _t("es_t_a2_16", "Поездка", "Мне нравится ездить на поезде.", "Lubię podróżować pociągiem.", "I like travelling by train.", ("Me gusta viajar en tren.",)),
            _t("es_t_a2_17", "Благодарность", "Спасибо за твою помощь.", "Dziękuję za twoją pomoc.", "Thank you for your help.", ("Gracias por tu ayuda.",)),
            _t("es_t_a2_18", "Время", "Я только что приехал.", "Właśnie przyjechałem.", "I have just arrived.", ("Acabo de llegar.",)),
            _t("es_t_a2_19", "Работа", "На этой неделе у меня много работы.", "W tym tygodniu mam dużo pracy.", "I have a lot of work this week.", ("Tengo mucho trabajo esta semana.",)),
            _t("es_t_a2_20", "Чат", "Сейчас я пишу сообщение.", "Teraz piszę wiadomość.", "Right now I am writing a message.", ("Ahora estoy escribiendo un mensaje.",)),
        ),
        "B1": (
            _t("es_t_b1_1", "Надежда", "Надеюсь, завтра будет хорошая погода.", "Mam nadzieję, że jutro będzie ładna pogoda.", "I hope the weather is nice tomorrow.", ("Espero que haga buen tiempo mañana.",)),
            _t("es_t_b1_2", "Совет", "На твоём месте я бы поговорил с командой.", "Na twoim miejscu porozmawiałbym z zespołem.", "In your place, I would talk to the team.", ("En tu lugar, hablaría con el equipo.", "En tu lugar hablaría con el equipo.")),
            _t("es_t_b1_3", "Опыт", "Я работаю здесь два года.", "Pracuję tu od dwóch lat.", "I have been working here for two years.", ("Llevo dos años trabajando aquí.",)),
            _t("es_t_b1_4", "Просьба", "Закройте окно, пожалуйста.", "Proszę zamknąć okno.", "Please close the window.", ("Por favor, cierre la ventana.", "Cierre la ventana, por favor.")),
            _t("es_t_b1_5", "Процесс", "Мы сейчас проверяем договор.", "Właśnie sprawdzamy umowę.", "We are reviewing the contract right now.", ("Estamos revisando el contrato.", "Ahora mismo estamos revisando el contrato.")),
            _t("es_t_b1_6", "Новость", "Поезд только что прибыл.", "Pociąg właśnie przyjechał.", "The train has just arrived.", ("El tren acaba de llegar.",)),
            _t("es_t_b1_7", "Документы", "Я отправил все документы.", "Wysłałem wszystkie dokumenty.", "I have sent all the documents.", ("He enviado todos los documentos.", "Envié todos los documentos.")),
            _t("es_t_b1_8", "Финансы", "Могу ли я изменить тариф?", "Czy mogę zmienić plan?", "Can I change my plan?", ("¿Puedo cambiar mi plan?", "Puedo cambiar de plan?")),
            _t("es_t_b1_9", "Аренда", "Когда возвращают депозит?", "Kiedy zwracana jest kaucja?", "When is the deposit returned?", ("¿Cuándo se devuelve el depósito?", "Cuándo devuelven la fianza?")),
            _t("es_t_b1_10", "Встречи", "Пожалуйста, подтвердите участие.", "Proszę potwierdzić udział.", "Please confirm your attendance.", ("Por favor, confirme su asistencia.", "Por favor, confirma tu asistencia.")),
            _t("es_t_b1_11", "Сервис", "Я хотел бы обменять этот товар.", "Chciałbym wymienić ten produkt.", "I would like to exchange this item.", ("Quisiera cambiar este producto.", "Me gustaría cambiar este producto.")),
            _t("es_t_b1_12", "Совет", "Тебе стоит поговорить с менеджером.", "Powinieneś porozmawiać z kierownikiem.", "You should talk to the manager.", ("Deberías hablar con el responsable.", "Deberías hablar con el gerente.")),
            _t("es_t_b1_13", "Планы", "Как только приеду, напишу тебе.", "Jak tylko przyjadę, napiszę do ciebie.", "As soon as I arrive, I will write to you.", ("En cuanto llegue, te escribo.", "En cuanto llegue, te escribiré.")),
            _t("es_t_b1_14", "Удалёнка", "Мы перенесли встречу на пятницу.", "Przenieśliśmy spotkanie na piątek.", "We moved the meeting to Friday.", ("Trasladamos la reunión al viernes.", "Hemos movido la reunión al viernes.")),
            _t("es_t_b1_15", "Жильё", "Аренда включает коммунальные услуги.", "Czynsz obejmuje opłaty za media.", "Rent includes utility bills.", ("El alquiler incluye los gastos.", "El alquiler incluye los suministros.")),
            _t("es_t_b1_16", "Транспорт", "Не думаю, что поезд придёт вовремя.", "Nie sądzę, żeby pociąg przyjechał na czas.", "I don't think the train will arrive on time.", ("No creo que el tren llegue a tiempo.",)),
            _t("es_t_b1_17", "Совет", "Советую тебе посетить этот район.", "Polecam ci odwiedzić tę dzielnicę.", "I recommend you visit that neighbourhood.", ("Te recomiendo que visites ese barrio.",)),
            _t("es_t_b1_18", "Событие", "Встреча проходит в третьей комнате.", "Spotkanie odbywa się w sali trzeciej.", "The meeting is in room three.", ("La reunión es en la sala tres.",)),
            _t("es_t_b1_19", "Кафе", "Я закажу кофе и счёт.", "Zamówię kawę i rachunek.", "I will order a coffee and the bill.", ("Voy a pedir un café y la cuenta.", "Pediré un café y la cuenta.")),
            _t("es_t_b1_20", "Город", "Встретимся напротив музея.", "Spotkajmy się naprzeciwko muzeum.", "Let's meet opposite the museum.", ("Quedamos enfrente del museo.",)),
        ),
        "B2": (
            _t("es_t_b2_1", "Уступка", "Несмотря на трудности, мы уложились в срок.", "Mimo trudności dotrzymaliśmy terminu.", "Despite the difficulties, we met the deadline.", ("A pesar de las dificultades, cumplimos el plazo.", "A pesar de las dificultades cumplimos el plazo.")),
            _t("es_t_b2_2", "Пассив", "Соглашение было подписано обеими сторонами.", "Umowa została podpisana przez obie strony.", "The agreement was signed by both parties.", ("El acuerdo fue firmado por ambas partes.",)),
            _t("es_t_b2_3", "Условие", "Если бы у нас было больше бюджета, мы бы расширили команду.", "Gdybyśmy mieli większy budżet, powiększylibyśmy zespół.", "If we had more budget, we would expand the team.", ("Si tuviéramos más presupuesto, ampliaríamos el equipo.",)),
            _t("es_t_b2_4", "Сроки", "К пятнице мы уже сдадим проект.", "Do piątku oddamy już projekt.", "By Friday we will have delivered the project.", ("Para el viernes ya habremos entregado el proyecto.",)),
            _t("es_t_b2_5", "Решения", "Решения принимаются на основе данных.", "Decyzje podejmuje się na podstawie danych.", "Decisions are made based on data.", ("Se toman decisiones basadas en datos.", "Las decisiones se toman con datos.")),
            _t("es_t_b2_6", "Прошлое", "Когда я пришёл, встреча уже закончилась.", "Kiedy przyszedłem, spotkanie już się skończyło.", "When I arrived, the meeting had already ended.", ("Cuando llegué, la reunión ya había terminado.",)),
            _t("es_t_b2_7", "Риски", "Нам нужно оценить риски.", "Musimy ocenić ryzyko.", "We need to assess the risks.", ("Necesitamos evaluar los riesgos.", "Debemos evaluar los riesgos.")),
            _t("es_t_b2_8", "Приватность", "Мы защищаем личные данные.", "Chronimy dane osobowe.", "We protect personal data.", ("Protegemos los datos personales.",)),
            _t("es_t_b2_9", "Экология", "Это снижает выбросы.", "To zmniejsza emisje.", "This reduces emissions.", ("Esto reduce las emisiones.",)),
            _t("es_t_b2_10", "Аудит", "Нам нужен независимый аудит.", "Potrzebujemy niezależnego audytu.", "We need an independent audit.", ("Necesitamos una auditoría independiente.",)),
            _t("es_t_b2_11", "Климат", "Города инвестируют в общественный транспорт.", "Miasta inwestują w transport publiczny.", "Cities are investing in public transport.", ("Las ciudades invierten en transporte público.",)),
            _t("es_t_b2_12", "Бюджет", "Без точных данных решение рискованно.", "Bez dokładnych danych decyzja jest ryzykowna.", "Without accurate data the decision is risky.", ("Sin datos precisos la decisión es arriesgada.",)),
            _t("es_t_b2_13", "Медиа", "Заголовок не отражает содержание статьи.", "Nagłówek nie oddaje treści artykułu.", "The headline does not reflect the article.", ("El titular no refleja el contenido del artículo.",)),
            _t("es_t_b2_14", "Переговоры", "Обе стороны подписали итоговый протокол.", "Obie strony podpisały protokół końcowy.", "Both sides signed the final protocol.", ("Ambas partes firmaron el protocolo final.",)),
            _t("es_t_b2_15", "Право", "Пользователь может отозвать согласие.", "Użytkownik może cofnąć zgodę.", "The user may withdraw consent.", ("El usuario puede retirar su consentimiento.",)),
            _t("es_t_b2_16", "Проверка", "Отправляю черновик, чтобы ты проверил.", "Wysyłam szkic, żebyś go sprawdził.", "I am sending the draft for you to review.", ("Te envío el borrador para que lo revises.",)),
            _t("es_t_b2_17", "Правила", "Важно, чтобы все прочитали правила.", "Konieczne jest, aby wszyscy przeczytali zasady.", "It is essential that everyone reads the rules.", ("Es imprescindible que todos lean las normas.",)),
            _t("es_t_b2_18", "Договор", "Договоры были подписаны вчера.", "Umowy zostały podpisane wczoraj.", "The contracts were signed yesterday.", ("Los contratos se firmaron ayer.",)),
            _t("es_t_b2_19", "Погода", "Несмотря на дождь, мы вышли.", "Mimo deszczu wyszliśmy.", "Despite the rain, we went out.", ("A pesar de la lluvia, salimos.",)),
            _t("es_t_b2_20", "Проект", "Несмотря на задержки, мы сдали проект.", "Mimo opóźnień oddaliśmy projekt.", "Despite the delays, we delivered the project.", ("A pesar de los retrasos, entregamos el proyecto.",)),
        ),
    },
    "it-pilot": {
        "A1": (
            _t("it_t_a1_1", "Кафе", "Кофе, пожалуйста.", "Kawę, proszę.", "A coffee, please.", ("Un caffè, per favore.", "Vorrei un caffè, per favore.")),
            _t("it_t_a1_2", "Магазин", "Можно оплатить картой?", "Czy mogę zapłacić kartą?", "Can I pay by card?", ("Posso pagare con la carta?",)),
            _t("it_t_a1_3", "Вокзал", "Один билет до Флоренции, пожалуйста.", "Poproszę bilet do Florencji.", "A ticket to Florence, please.", ("Un biglietto per Firenze, per favore.",)),
            _t("it_t_a1_4", "Город", "Извините, где музей?", "Przepraszam, gdzie jest muzeum?", "Excuse me, where is the museum?", ("Scusi, dov'è il museo?", "Mi scusi, dov'è il museo?")),
            _t("it_t_a1_5", "Знакомство", "Меня зовут Анна.", "Mam na imię Anna.", "My name is Anna.", ("Mi chiamo Anna.",)),
            _t("it_t_a1_6", "Отель", "Во сколько завтрак?", "O której jest śniadanie?", "What time is breakfast?", ("A che ora è la colazione?",)),
            _t("it_t_a1_7", "Погода", "На улице холодно.", "Na zewnątrz jest zimno.", "It is cold outside.", ("Fa freddo fuori.",)),
            _t("it_t_a1_8", "Еда", "Стакан воды, пожалуйста.", "Szklankę wody, proszę.", "A glass of water, please.", ("Un bicchiere d'acqua, per favore.",)),
            _t("it_t_a1_9", "Работа", "Я работаю в офисе.", "Pracuję w biurze.", "I work in an office.", ("Lavoro in ufficio.", "Io lavoro in ufficio.")),
            _t("it_t_a1_10", "Покупки", "Сколько это стоит?", "Ile to kosztuje?", "How much does this cost?", ("Quanto costa?", "Quanto costa questo?")),
            _t("it_t_a1_11", "Кафе", "Один эспрессо, пожалуйста.", "Jedno espresso, proszę.", "One espresso, please.", ("Un espresso, per favore.", "Un caffè, per favore.")),
            _t("it_t_a1_12", "Город", "Где находится аптека?", "Gdzie jest apteka?", "Where is the pharmacy?", ("Dov'è la farmacia?", "Dove si trova la farmacia?")),
            _t("it_t_a1_13", "Время", "Который час?", "Która godzina?", "What time is it?", ("Che ora è?", "Che ore sono?")),
            _t("it_t_a1_14", "Приветствие", "Приятно познакомиться!", "Miło mi cię poznać!", "Nice to meet you!", ("Piacere di conoscerti!", "Piacere!")),
            _t("it_t_a1_15", "Транспорт", "Билет в Рим, пожалуйста.", "Bilet do Rzymu, proszę.", "A ticket to Rome, please.", ("Un biglietto per Roma, per favore.",)),
            _t("it_t_a1_16", "Возраст", "Мне двадцать пять лет.", "Mam dwadzieścia pięć lat.", "I am twenty-five years old.", ("Ho venticinque anni.",)),
            _t("it_t_a1_17", "Страна", "Я живу в Италии два года.", "Mieszkam we Włoszech od dwóch lat.", "I have lived in Italy for two years.", ("Abito in Italia da due anni.",)),
            _t("it_t_a1_18", "Город", "Рядом с домом много парков.", "Blisko domu jest wiele parków.", "There are many parks near home.", ("Ci sono molti parchi vicino a casa.",)),
            _t("it_t_a1_19", "Время", "Сейчас половина второго.", "Jest wpół do drugiej.", "It is half past one.", ("È l’una e mezza.", "È l'una e mezza.")),
            _t("it_t_a1_20", "Магазин", "Эта куртка есть в синем цвете?", "Czy ta kurtka jest w kolorze niebieskim?", "Do you have this jacket in blue?", ("Avete questa giacca in blu?",)),
        ),
        "A2": (
            _t("it_t_a2_1", "Ресторан", "Счёт, пожалуйста.", "Rachunek, proszę.", "The bill, please.", ("Il conto, per favore.",)),
            _t("it_t_a2_2", "Бронь", "Я хотел бы забронировать столик на двоих.", "Chciałbym zarezerwować stolik dla dwóch osób.", "I would like to book a table for two.", ("Vorrei prenotare un tavolo per due.", "Vorrei prenotare un tavolo per due persone.")),
            _t("it_t_a2_3", "Врач", "У меня болит голова со вчерашнего дня.", "Od wczoraj boli mnie głowa.", "I have had a headache since yesterday.", ("Ho mal di testa da ieri.",)),
            _t("it_t_a2_4", "Выходные", "Вчера мы ездили в Болонью.", "Wczoraj pojechaliśmy do Bolonii.", "Yesterday we went to Bologna.", ("Ieri siamo andati a Bologna.",)),
            _t("it_t_a2_5", "Покупки", "Можно примерить эту футболку?", "Czy mogę przymierzyć tę koszulkę?", "Can I try on this T-shirt?", ("Posso provare questa maglietta?",)),
            _t("it_t_a2_6", "Wi-Fi", "Какой пароль от Wi-Fi?", "Jakie jest hasło do Wi-Fi?", "What is the Wi-Fi password?", ("Qual è la password del Wi-Fi?",)),
            _t("it_t_a2_7", "Музей", "Где находится вход?", "Gdzie jest wejście?", "Where is the entrance?", ("Dov'è l'ingresso?", "Dove si trova l'ingresso?")),
            _t("it_t_a2_8", "Ужин", "Спасибо за приглашение.", "Dziękuję za zaproszenie.", "Thank you for the invitation.", ("Grazie per l'invito.", "Grazie dell'invito.")),
            _t("it_t_a2_9", "Почта", "Я хочу отправить посылку.", "Chcę wysłać paczkę.", "I want to send a parcel.", ("Vorrei spedire un pacco.",)),
            _t("it_t_a2_10", "Вода", "Нет горячей воды.", "Nie ma ciepłej wody.", "There is no hot water.", ("Non c'è acqua calda.",)),
            _t("it_t_a2_11", "Рынок", "Возьму килограмм свежих яблок.", "Wezmę kilogram świeżych jabłek.", "I will take a kilo of fresh apples.", ("Prendo un chilo di mele fresche.",)),
            _t("it_t_a2_12", "Почта", "Я хочу отправить эту посылку.", "Chcę wysłać tę paczkę.", "I want to send this parcel.", ("Vorrei spedire questo pacco.", "Voglio spedire questo pacco.")),
            _t("it_t_a2_13", "Погода", "Сегодня очень ветрено.", "Dzisiaj jest bardzo wietrznie.", "Today it is very windy.", ("Oggi tira molto vento.", "Oggi c'è molto vento.")),
            _t("it_t_a2_14", "Здоровье", "Мне нужен рецепт на лекарство.", "Potrzebuję recepty na lek.", "I need a prescription for the medicine.", ("Mi serve la ricetta per il farmaco.", "Ho bisogno della ricetta.")),
            _t("it_t_a2_15", "Отдых", "На выходных мы едем на озеро.", "W weekend jedziemy nad jezioro.", "At the weekend we are going to the lake.", ("Nel fine settimana andiamo al lago.",)),
            _t("it_t_a2_16", "Здоровье", "Я иду к врачу в четыре.", "Idę do lekarza o czwartej.", "I am going to the doctor at four.", ("Vado dal medico alle quattro.",)),
            _t("it_t_a2_17", "Дорога", "Я дохожу пешком за полчаса.", "Pieszo zajmuje mi to pół godziny.", "It takes me half an hour on foot.", ("Ci metto mezz’ora a piedi.", "Ci metto mezz'ora a piedi.")),
            _t("it_t_a2_18", "Музей", "Мне нравятся музеи Флоренции.", "Lubię muzea we Florencji.", "I like the museums in Florence.", ("Mi piacciono i musei di Firenze.",)),
            _t("it_t_a2_19", "Сравнение", "Этот маршрут лучше другого.", "Ta trasa jest lepsza od drugiej.", "This route is better than the other.", ("Questo percorso è migliore dell’altro.", "Questo percorso è migliore dell'altro.")),
            _t("it_t_a2_20", "Магазин", "Извините, где примерочные?", "Przepraszam, gdzie są przymierzalnie?", "Excuse me, where are the fitting rooms?", ("Mi scusi, dove sono i camerini?",)),
        ),
        "B1": (
            _t("it_t_b1_1", "Совет", "На твоём месте я бы позвонил в поддержку.", "Na twoim miejscu zadzwoniłbym do wsparcia.", "In your place, I would call support.", ("Al tuo posto chiamerei l'assistenza.", "Al tuo posto, chiamerei subito l'assistenza.")),
            _t("it_t_b1_2", "Мнение", "Я думаю, что договор понятный.", "Myślę, że umowa jest jasna.", "I think the contract is clear.", ("Penso che il contratto sia chiaro.", "Penso che questo contratto sia molto chiaro.")),
            _t("it_t_b1_3", "Банк", "Я не узнаю этот платёж.", "Nie rozpoznaję tej płatności.", "I do not recognise this payment.", ("Non riconosco questo pagamento.", "Non riconosco questo addebito.")),
            _t("it_t_b1_4", "Работа", "Мы сейчас готовим презентацию.", "Teraz przygotowujemy prezentację.", "We are preparing the presentation right now.", ("Stiamo preparando la presentazione.",)),
            _t("it_t_b1_5", "Привычки", "Я стараюсь гулять каждый день.", "Staram się spacerować codziennie.", "I try to walk every day.", ("Cerco di camminare ogni giorno.",)),
            _t("it_t_b1_6", "Госуслуги", "Какие документы нужны?", "Jakie dokumenty są potrzebne?", "Which documents are needed?", ("Quali documenti servono?",)),
            _t("it_t_b1_7", "Привычки", "Я пью больше воды.", "Piję więcej wody.", "I drink more water.", ("Bevo più acqua.",)),
            _t("it_t_b1_8", "Спринт", "Мы готовы к следующему этапу.", "Jesteśmy gotowi na kolejny etap.", "We are ready for the next phase.", ("Siamo pronti per la prossima fase.",)),
            _t("it_t_b1_9", "Команда", "Спасибо за помощь.", "Dziękuję za pomoc.", "Thank you for your help.", ("Grazie per l'aiuto.", "Grazie dell'aiuto.")),
            _t("it_t_b1_10", "Аренда", "Когда возвращают депозит?", "Kiedy zwracana jest kaucja?", "When is the deposit returned?", ("Quando viene restituito il deposito?",)),
            _t("it_t_b1_11", "Встречи", "Мы отправим итоги завтра.", "Wyślemy podsumowanie jutro.", "We will send the summary tomorrow.", ("Invieremo il riepilogo domani.",)),
            _t("it_t_b1_12", "Сервис", "Техник приедет во вторник утром.", "Technik przyjedzie we wtorek rano.", "The technician will arrive Tuesday morning.", ("Il tecnico verrà martedì mattina.", "Il tecnico arriverà martedì mattina.")),
            _t("it_t_b1_13", "Совет", "Я бы проверил условия контракта.", "Sprawdziłbym warunki umowy.", "I would check the contract terms.", ("Controllerei le condizioni del contratto.",)),
            _t("it_t_b1_14", "Работа", "Команда готова к запуску.", "Zespół jest gotowy do startu.", "The team is ready for launch.", ("Il team è pronto per il lancio.", "La squadra è pronta per il lancio.")),
            _t("it_t_b1_15", "Планы", "Если пойдёт дождь, останемся дома.", "Jeśli spadnie deszcz, zostaniemy w domu.", "If it rains, we will stay at home.", ("Se piove, restiamo a casa.", "Se pioverà, resteremo a casa.")),
            _t("it_t_b1_16", "Привычки", "Перед выходом я проверяю ключи.", "Przed wyjściem sprawdzam klucze.", "Before leaving, I check my keys.", ("Prima di uscire controllo le chiavi.",)),
            _t("it_t_b1_17", "Сомнение", "Я не уверен, что он получил письмо.", "Nie jestem pewien, czy dostał wiadomość.", "I am not sure he received the message.", ("Non sono sicuro che abbia ricevuto il messaggio.",)),
            _t("it_t_b1_18", "Встреча", "Предупреди меня до начала встречи.", "Daj mi znać przed rozpoczęciem spotkania.", "Let me know before the meeting starts.", ("Avvisami prima che inizi la riunione.",)),
            _t("it_t_b1_19", "Транспорт", "Поезд вот-вот отправится.", "Pociąg zaraz odjedzie.", "The train is about to depart.", ("Il treno sta per partire.",)),
            _t("it_t_b1_20", "Переговоры", "Мы подтвердим сроки в понедельник.", "Potwierdzimy terminy w poniedziałek.", "We will confirm the timelines on Monday.", ("Confermeremo i tempi lunedì.",)),
        ),
        "B2": (
            _t("it_t_b2_1", "Условие", "Если бы у нас было больше времени, мы бы проверили данные.", "Gdybyśmy mieli więcej czasu, sprawdzilibyśmy dane.", "If we had more time, we would check the data.", ("Se avessimo più tempo, controlleremmo i dati.", "Se avessimo più tempo controlleremmo i dati.")),
            _t("it_t_b2_2", "Уступка", "Несмотря на ограничения, мы уложились в срок.", "Mimo ograniczeń dotrzymaliśmy terminu.", "Despite the limits, we met the deadline.", ("Nonostante i limiti, abbiamo rispettato i tempi.", "Nonostante le risorse limitate, abbiamo rispettato i tempi.")),
            _t("it_t_b2_3", "Пассив", "Проект был утверждён вчера.", "Projekt został zatwierdzony wczoraj.", "The project was approved yesterday.", ("Il progetto è stato approvato ieri.",)),
            _t("it_t_b2_4", "Приватность", "Мы защищаем личные данные.", "Chronimy dane osobowe.", "We protect personal data.", ("Proteggiamo i dati personali.", "Tuteliamo i dati personali.")),
            _t("it_t_b2_5", "Экология", "Это снижает выбросы.", "To zmniejsza emisje.", "This reduces emissions.", ("Questo riduce le emissioni.", "Riduce le emissioni.")),
            _t("it_t_b2_6", "Дискуссия", "Давайте посмотрим на факты.", "Spójrzmy na fakty.", "Let's look at the facts.", ("Guardiamo i fatti.", "Vediamo i fatti.")),
            _t("it_t_b2_7", "Логистика", "Нам нужен резервный поставщик.", "Potrzebujemy rezerwowego dostawcy.", "We need a backup supplier.", ("Ci serve un fornitore di riserva.", "Abbiamo bisogno di un fornitore alternativo.")),
            _t("it_t_b2_8", "Климат", "Нужны долгосрочные инвестиции.", "Potrzebne są inwestycje długoterminowe.", "Long-term investments are needed.", ("Servono investimenti a lungo termine.",)),
            _t("it_t_b2_9", "Аудит", "Нам нужен независимый аудит.", "Potrzebujemy niezależnego audytu.", "We need an independent audit.", ("Ci serve un audit indipendente.",)),
            _t("it_t_b2_10", "Этика", "Контроль человека необходим.", "Nadzór człowieka jest niezbędny.", "Human oversight is essential.", ("La supervisione umana è essenziale.",)),
            _t("it_t_b2_11", "Города", "Велодорожки снижают трафик в центре.", "Ścieżki rowerowe zmniejszają ruch w centrum.", "Cycle lanes reduce downtown traffic.", ("Le piste ciclabili riducono il traffico in centro.",)),
            _t("it_t_b2_12", "Медиа", "Необходимо проверять первоисточник.", "Należy weryfikować źródło pierwotne.", "We must verify the primary source.", ("Occorre verificare la fonte primaria.", "Bisogna verificare la fonte primaria.")),
            _t("it_t_b2_13", "Бюджет", "Сокращение расходов требует плана.", "Cięcie kosztów wymaga planu.", "Cost reduction requires a clear plan.", ("La riduzione dei costi richiede un piano.",)),
            _t("it_t_b2_14", "Договор", "Пункт действует до конца года.", "Klauzula obowiązuje do końca roku.", "The clause remains valid until year-end.", ("La clausola resta valida fino a fine anno.",)),
            _t("it_t_b2_15", "Исследования", "Отчёт основан на свежих данных.", "Raport opiera się na aktualnych danych.", "The report is based on recent data.", ("Il rapporto si basa su dati recenti.",)),
            _t("it_t_b2_16", "Подготовка", "Отправляю детали, чтобы ты мог подготовиться.", "Wysyłam szczegóły, abyś mógł się przygotować.", "I am sending details so you can prepare.", ("Ti mando i dettagli affinché tu possa prepararti.",)),
            _t("it_t_b2_17", "Безопасность", "Необходимо, чтобы все обновили пароль.", "Konieczne jest, aby wszyscy zaktualizowali hasło.", "Everyone must update their password.", ("È necessario che tutti aggiornino la password.",)),
            _t("it_t_b2_18", "Энергия", "Мы отслеживаем расход в реальном времени.", "Monitorujemy zużycie w czasie rzeczywistym.", "We monitor usage in real time.", ("Monitoriamo i consumi in tempo reale.",)),
            _t("it_t_b2_19", "Событие", "Когда мы пришли, конференция уже закончилась.", "Kiedy przyszliśmy, konferencja już się skończyła.", "When we arrived, the conference had already ended.", ("Quando siamo arrivati, la conferenza era già terminata.", "Quando siamo arrivati, la conferenza era già finita.")),
            _t("it_t_b2_20", "Миграция", "Поэтапный перенос предотвращает сбои.", "Stopniowa migracja zapobiega przerwom.", "Gradual migration prevents outages.", ("La migrazione graduale evita interruzioni.",)),
        ),
    },
    "en": {
        "A1": (
            _t("en_t_a1_1", "Café", "Кофе с молоком, пожалуйста.", "Kawę z mlekiem, proszę.", "Coffee with milk, please.", ("A coffee with milk, please.", "Coffee with milk, please.")),
            _t("en_t_a1_2", "Shopping", "Можно оплатить картой?", "Czy mogę zapłacić kartą?", "Can I pay by card?", ("Can I pay by card?",)),
            _t("en_t_a1_3", "Hotel", "У меня есть бронь.", "Mam rezerwację.", "I have a reservation.", ("I have a reservation.", "I have made a reservation.")),
            _t("en_t_a1_4", "Directions", "Идите прямо и поверните налево.", "Proszę iść prosto i skręcić w lewo.", "Go straight and turn left.", ("Go straight and turn left.",)),
            _t("en_t_a1_5", "Weather", "На улице холодно.", "Na zewnątrz jest zimno.", "It is cold outside.", ("It is cold outside.", "It's cold outside.")),
            _t("en_t_a1_6", "Routine", "Я встаю в семь.", "Wstaję o siódmej.", "I get up at seven.", ("I get up at seven.", "I wake up at seven.")),
            _t("en_t_a1_7", "Home", "Квартира светлая и тихая.", "Mieszkanie jest jasne i ciche.", "The flat is bright and quiet.", ("The flat is bright and quiet.", "My flat is bright and quiet.")),
            _t("en_t_a1_8", "Café", "Стакан воды, пожалуйста.", "Szklankę wody, proszę.", "A glass of water, please.", ("A glass of water, please.", "Can I have a glass of water, please?")),
            _t("en_t_a1_9", "Routine", "Я пью кофе утром.", "Piję kawę rano.", "I drink coffee in the morning.", ("I drink coffee in the morning.", "I have coffee in the morning.")),
            _t("en_t_a1_10", "Shopping", "Пакет, пожалуйста.", "Torbę, proszę.", "A bag, please.", ("A bag, please.", "Can I have a bag, please?")),
            _t("en_t_a1_11", "Weather", "Сегодня солнечно и тепло.", "Dziś jest słonecznie i ciepło.", "It is sunny and warm today.", ("It is sunny and warm today.", "Today it is sunny and warm.")),
            _t("en_t_a1_12", "Cafe", "Сколько стоит этот сэндвич?", "Ile kosztuje ta kanapka?", "How much is this sandwich?", ("How much is this sandwich?", "How much does this sandwich cost?")),
            _t("en_t_a1_13", "City", "Аптека слева от банка.", "Apteka jest po lewej stronie banku.", "The pharmacy is on the left of the bank.", ("The pharmacy is on the left of the bank.", "The pharmacy is to the left of the bank.")),
            _t("en_t_a1_14", "Time", "Магазин открывается в девять.", "Sklep otwiera się o dziewiątej.", "The shop opens at nine.", ("The shop opens at nine.", "The store opens at nine.")),
            _t("en_t_a1_15", "Home", "У нас светлая кухня.", "Mamy jasną kuchnię.", "We have a bright kitchen.", ("We have a bright kitchen.",)),
            _t("en_t_a1_16", "Family", "В саду трое детей.", "W ogrodzie jest troje dzieci.", "There are three children in the garden.", ("There are three children in the garden.",)),
            _t("en_t_a1_17", "Skills", "Она говорит по-английски и по-польски.", "Mówi po angielsku i po polsku.", "She speaks English and Polish.", ("She speaks English and Polish.", "She can speak English and Polish.")),
            _t("en_t_a1_18", "Shopping", "Сколько стоят эти туфли?", "Ile kosztują te buty?", "How much are these shoes?", ("How much are these shoes?", "How much do these shoes cost?")),
            _t("en_t_a1_19", "Clothes", "Можно примерить это пальто?", "Czy mogę przymierzyć ten płaszcz?", "Can I try on this coat?", ("Can I try on this coat?", "May I try on this coat?")),
            _t("en_t_a1_20", "Music", "Я играю на гитаре по воскресеньям.", "Gram na gitarze w niedziele.", "I play the guitar on Sundays.", ("I play the guitar on Sundays.", "I practise playing the guitar on Sundays.")),
        ),
        "A2": (
            _t("en_t_a2_1", "Weekend", "Вчера я ходил в парк.", "Wczoraj poszedłem do parku.", "Yesterday I went to the park.", ("Yesterday I went to the park.", "I went to the park yesterday.")),
            _t("en_t_a2_2", "Health", "У меня болит горло.", "Boli mnie gardło.", "I have a sore throat.", ("I have a sore throat.", "I have had a sore throat.")),
            _t("en_t_a2_3", "Transport", "Я опоздал на пересадку.", "Spóźniłem się na przesiadkę.", "I missed my connection.", ("I missed my connection.",)),
            _t("en_t_a2_4", "Restaurant", "Мы забронировали столик на двоих.", "Zarezerwowaliśmy stolik dla dwojga.", "We booked a table for two.", ("We booked a table for two.",)),
            _t("en_t_a2_5", "Pharmacy", "У меня болит голова.", "Boli mnie głowa.", "I have a headache.", ("I have a headache.", "I've got a headache.")),
            _t("en_t_a2_6", "Post", "Сколько стоит доставка?", "Ile kosztuje dostawa?", "How much is delivery?", ("How much is delivery?", "How much does delivery cost?")),
            _t("en_t_a2_7", "Flights", "У меня одно место багажа.", "Mam jedną sztukę bagażu.", "I have one piece of luggage.", ("I have one piece of luggage.", "I have one suitcase.")),
            _t("en_t_a2_8", "Museum", "Где находится вход?", "Gdzie jest wejście?", "Where is the entrance?", ("Where is the entrance?", "Where is the museum entrance?")),
            _t("en_t_a2_9", "Plans", "Встретимся в шесть.", "Spotkajmy się o szóstej.", "Let's meet at six.", ("Let's meet at six.", "Let us meet at six.")),
            _t("en_t_a2_10", "Work", "Я обычно езжу на метро.", "Zwykle jeżdżę metrem.", "I usually take the underground.", ("I usually take the underground.", "I usually take the subway.")),
            _t("en_t_a2_11", "Home", "Я помою посуду после ужина.", "Pozmywam naczynia po kolacji.", "I will wash the dishes after dinner.", ("I will wash the dishes after dinner.", "I'll wash the dishes after dinner.")),
            _t("en_t_a2_12", "Sport", "Мы играем в теннис по субботам.", "Gramy w tenisa w soboty.", "We play tennis on Saturdays.", ("We play tennis on Saturdays.",)),
            _t("en_t_a2_13", "Health", "Тебе нужно больше отдыхать.", "Powinieneś więcej odpoczywać.", "You need to rest more.", ("You need to rest more.", "You should rest more.")),
            _t("en_t_a2_14", "Plans", "Вечером мы встречаемся с друзьями.", "Wieczorem spotykamy się ze znajomymi.", "We are meeting friends this evening.", ("We are meeting friends this evening.", "We're meeting friends tonight.")),
            _t("en_t_a2_15", "Hotel", "Завтрак включён в стоимость.", "Śniadanie jest wliczone w cenę.", "Breakfast is included in the price.", ("Breakfast is included in the price.",)),
            _t("en_t_a2_16", "Food", "У нас не осталось молока.", "Nie zostało nam mleka.", "We don't have any milk left.", ("We don't have any milk left.", "We do not have any milk left.")),
            _t("en_t_a2_17", "Skills", "Она очень хорошо говорит по-английски.", "Mówi bardzo dobrze po angielsku.", "She speaks English very well.", ("She speaks English very well.",)),
            _t("en_t_a2_18", "Travel", "Мы прибыли в Лондон в полночь.", "Dotarliśmy do Londynu o północy.", "We arrived in London at midnight.", ("We arrived in London at midnight.",)),
            _t("en_t_a2_19", "Bank", "Я потерял банковскую карту утром.", "Zgubiłem kartę bankową rano.", "I lost my bank card this morning.", ("I lost my bank card this morning.", "I lost my card this morning.")),
            _t("en_t_a2_20", "Library", "Я хочу оформить читательский билет.", "Chcę wyrobić kartę biblioteczną.", "I would like to register for a library card.", ("I want to get a library card.", "I would like to register for a library card.")),
        ),
        "B1": (
            _t("en_t_b1_1", "Rental", "Когда возвращают депозит?", "Kiedy zwracana jest kaucja?", "When is the deposit returned?", ("When is the deposit returned?",)),
            _t("en_t_b1_2", "Complaint", "Я хотел бы запросить полный возврат.", "Chciałbym poprosić o pełny zwrot.", "I would like to request a full refund.", ("I would like to request a full refund.",)),
            _t("en_t_b1_3", "Work", "Нам стоит сохранить гибкий график.", "Powinniśmy zachować elastyczne godziny.", "We should keep flexible hours.", ("We should keep flexible hours.",)),
            _t("en_t_b1_4", "Events", "Пожалуйста, подтвердите участие.", "Proszę potwierdzić udział.", "Please confirm your attendance.", ("Please confirm your attendance.", "Could you confirm your attendance?")),
            _t("en_t_b1_5", "Insurance", "Я отправил все документы.", "Wysłałem wszystkie dokumenty.", "I have sent all the documents.", ("I have sent all the documents.", "I sent all the documents.")),
            _t("en_t_b1_6", "Finance", "Могу ли я изменить тариф?", "Czy mogę zmienić plan?", "Can I change my plan?", ("Can I change my plan?", "Could I change my plan?")),
            _t("en_t_b1_7", "Feedback", "Мне понравилась структура отчёта.", "Podobała mi się struktura raportu.", "I liked the structure of the report.", ("I liked the structure of the report.", "I really liked the report structure.")),
            _t("en_t_b1_8", "Marketing", "Нам стоит протестировать два варианта.", "Powinniśmy przetestować dwie opcje.", "We should test two options.", ("We should test two options.", "We should test two versions.")),
            _t("en_t_b1_9", "Schedule", "Мы работаем в офисе два дня в неделю.", "Pracujemy w biurze dwa dni w tygodniu.", "We work in the office two days a week.", ("We work in the office two days a week.",)),
            _t("en_t_b1_10", "Travel", "Поезд задержался на двадцать минут.", "Pociąg spóźnił się o dwadzieścia minut.", "The train was delayed by twenty minutes.", ("The train was delayed by twenty minutes.", "The train was twenty minutes late.")),
            _t("en_t_b1_11", "Booking", "Включает ли бронь бесплатную отмену?", "Czy rezerwacja obejmuje bezpłatne anulowanie?", "Does the booking include free cancellation?", ("Does the booking include free cancellation?", "Does this booking include free cancellation?")),
            _t("en_t_b1_12", "Team", "Я работаю в этой команде три года.", "Pracuję w tym zespole od trzech lat.", "I have worked on this team for three years.", ("I have worked on this team for three years.", "I have been working in this team for three years.")),
            _t("en_t_b1_13", "Feedback", "Спасибо за подробный отзыв.", "Dziękuję za szczegółową opinię.", "Thank you for the detailed feedback.", ("Thank you for the detailed feedback.", "Thanks for the detailed feedback.")),
            _t("en_t_b1_14", "Support", "Пожалуйста, перезагрузите роутер.", "Proszę uruchomić ponownie router.", "Please restart the router.", ("Please restart the router.",)),
            _t("en_t_b1_15", "Environment", "Мы сокращаем использование пластика.", "Ograniczamy zużycie plastiku.", "We are reducing plastic usage.", ("We are reducing plastic usage.", "We reduce plastic use.")),
            _t("en_t_b1_16", "Home", "Я живу в Варшаве с 2021 года.", "Mieszkam w Warszawie od 2021 roku.", "I have lived in Warsaw since 2021.", ("I have lived in Warsaw since 2021.",)),
            _t("en_t_b1_17", "Meetings", "С нетерпением жду встречи на следующей неделе.", "Cieszę się na spotkanie w przyszłym tygodniu.", "I look forward to meeting you next week.", ("I look forward to meeting you next week.",)),
            _t("en_t_b1_18", "Rent", "Коммунальные услуги включены в аренду?", "Czy rachunki są wliczone w czynsz?", "Are utility bills included in the rent?", ("Are utility bills included in the rent?",)),
            _t("en_t_b1_19", "Team", "Я настроил локальную среду за час.", "Skonfigurowałem lokalne środowisko w godzinę.", "I set up the local environment in an hour.", ("I set up the local environment in an hour.",)),
            _t("en_t_b1_20", "City", "Она спросила, где ближайший вокзал.", "Zapytała, gdzie jest najbliższy dworzec.", "She asked where the nearest station was.", ("She asked where the nearest station was.",)),
        ),
        "B2": (
            _t("en_t_b2_1", "AI Ethics", "Контроль со стороны человека необходим.", "Nadzór człowieka jest niezbędny.", "Human oversight is essential.", ("Human oversight is essential.",)),
            _t("en_t_b2_2", "Audit", "Нам нужен независимый аудит.", "Potrzebujemy niezależnego audytu.", "We need an independent audit.", ("We need an independent audit.", "We require an independent audit.")),
            _t("en_t_b2_3", "Leadership", "Нам нужно оценить риски.", "Musimy ocenić ryzyko.", "We need to assess the risks.", ("We need to assess the risks.", "We should assess the risks.")),
            _t("en_t_b2_4", "Privacy", "Ваши данные надёжно защищены.", "Twoje dane są bezpiecznie chronione.", "Your data is securely protected.", ("Your data is securely protected.", "The data is securely protected.")),
            _t("en_t_b2_5", "Research", "Данные подтверждают нашу гипотезу.", "Dane potwierdzają naszą hipotezę.", "The data supports our hypothesis.", ("The data supports our hypothesis.", "The data support our hypothesis.")),
            _t("en_t_b2_6", "Condition", "Если бы мы знали раньше, мы бы сэкономили время.", "Gdybyśmy wiedzieli wcześniej, zaoszczędzilibyśmy czas.", "Had we known earlier, we would have saved time.", ("Had we known earlier, we would have saved time.", "If we had known earlier, we would have saved time.")),
            _t("en_t_b2_7", "Macro", "Нам нужна финансовая подушка.", "Potrzebujemy poduszki finansowej.", "We need a financial buffer.", ("We need a financial buffer.", "We need a cash reserve.")),
            _t("en_t_b2_8", "Cities", "Зелёные коридоры снижают температуру на улице.", "Zielone korytarze obniżają temperaturę na ulicy.", "Green corridors lower street temperatures.", ("Green corridors lower street temperatures.",)),
            _t("en_t_b2_9", "Governance", "Чёткие критерии укрепляют доверие.", "Jasne kryteria budują zaufanie.", "Clear criteria build trust.", ("Clear criteria build trust.", "Clear criteria strengthen trust.")),
            _t("en_t_b2_10", "Policy", "Новые правила вступят в силу в следующем квартале.", "Nowe zasady wejdą w życie w przyszłym kwartale.", "The new rules will take effect next quarter.", ("The new rules will take effect next quarter.",)),
            _t("en_t_b2_11", "Security", "Двухфакторная аутентификация обязательна.", "Uwierzytelnianie dwuskładnikowe jest obowiązkowe.", "Two-factor authentication is mandatory.", ("Two-factor authentication is mandatory.", "Two-factor authentication is required.")),
            _t("en_t_b2_12", "Governance", "Правила должны быть прозрачными.", "Zasady powinny być przejrzyste.", "The rules must be transparent.", ("The rules must be transparent.", "Rules should be transparent.")),
            _t("en_t_b2_13", "Audit", "Если бы мы протестировали раньше, нашли бы ошибку.", "Gdybyśmy przetestowali wcześniej, znaleźlibyśmy błąd.", "If we had tested earlier, we would have caught the bug.", ("If we had tested earlier, we would have caught the bug.",)),
            _t("en_t_b2_14", "Ethics", "Наборы данных нужно проверять на предвзятость.", "Zbiory danych trzeba sprawdzać pod kątem stronniczości.", "Datasets must be checked for bias.", ("Datasets must be checked for bias.", "Datasets should be checked for bias.")),
            _t("en_t_b2_15", "Strategy", "Регулярные обзоры выявляют риски заранее.", "Regularne przeglądy wcześnie wykrywają ryzyka.", "Regular reviews identify risks early.", ("Regular reviews identify risks early.",)),
            _t("en_t_b2_16", "Delivery", "К пятнице мы завершим миграцию.", "Do piątku zakończymy migrację.", "By Friday, we will have finished the migration.", ("By Friday, we will have finished the migration.",)),
            _t("en_t_b2_17", "Roadmap", "Нам нужно согласовать приоритеты на квартал.", "Musimy uzgodnić priorytety na kwartał.", "We need to align on priorities for the quarter.", ("We need to align on priorities for the quarter.",)),
            _t("en_t_b2_18", "Review", "Отчёт нужно проверить до публикации.", "Raport musi zostać sprawdzony przed publikacją.", "The report needs to be reviewed before publishing.", ("The report needs to be reviewed before publishing.", "The report needs to be reviewed before we publish it.")),
            _t("en_t_b2_19", "Research", "Нейтральные вопросы показывают реальное поведение.", "Neutralne pytania ujawniają prawdziwe zachowania.", "Neutral questions reveal how users actually behave.", ("Neutral questions reveal real behaviour.", "Neutral questions reveal how users actually behave.")),
            _t("en_t_b2_20", "Incidents", "Едва я сел, как зазвонил телефон.", "Ledwo usiadłem, a zadzwonił telefon.", "Hardly had I sat down when the phone rang.", ("Hardly had I sat down when the phone rang.",)),
        ),
    },
}


@never_cache
@require_browser_user
@require_http_methods(["GET", "POST"])
def practice_translate_view(request):
    study_lang = active_web_code(request)
    ui_lang = (get_language() or "ru").split("-", 1)[0].lower()
    level, levels = _selected_level(request, study_lang)
    course_bank = TRANSLATE_BANK.get(study_lang, TRANSLATE_BANK["pl"])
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
        prompt_lang = ("en" if study_lang == "pl" else "ru") if ui_lang == study_lang else ui_lang
        for q in questions:
            raw = " ".join((request.POST.get(f"answer_{q.id}") or "").split())
            norm = _normalize(raw)
            ok = bool(norm) and any(norm == _normalize(ans) for ans in q.answers)
            if ok:
                score += 1
            results.append({
                "id": q.id,
                "tag": q.tag,
                "prompt": q.prompt.get(prompt_lang, q.prompt["ru"]),
                "given": raw or "—",
                "expected": q.answers[0],
                "is_correct": ok,
            })
        record_drill_completion(request, study_lang, f"drill-translate-{pool_level.lower()}")
    else:
        questions = random.sample(pool, min(5, len(pool)))

    prompt_lang = ("en" if study_lang == "pl" else "ru") if ui_lang == study_lang else ui_lang
    return render(request, "practice_translate.html", {
        "copy": drill_copy(ui_lang),
        "study_lang": study_lang,
        "lang_attr": "it" if study_lang == "it-pilot" else study_lang,
        "level": pool_level,
        "fallback_notice": drill_fallback_notice(level, pool_level, ui_lang),
        "levels": levels,
        "questions": [
            {
                "id": q.id,
                "tag": q.tag,
                "prompt": q.prompt.get(prompt_lang, q.prompt["ru"]),
                "hint": q.hint,
            }
            for q in questions
        ],
        "results": results,
        "score": score,
        "total": len(questions),
        "practice_url": reverse("practice-hub"),
        "navigation_section_override": "practice",
    })
