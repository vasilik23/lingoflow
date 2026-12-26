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
from polskiflow.practice_drills import _selected_level, drill_copy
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
        ),
        "A2": (
            _t("pl_t_a2_1", "Отель", "У меня есть бронь.", "Mam rezerwację.", "I have a reservation.", ("Mam rezerwację.", "Zarezerwowałem pokój.")),
            _t("pl_t_a2_2", "Ресторан", "Счёт, пожалуйста.", "Poproszę rachunek.", "The bill, please.", ("Poproszę rachunek.", "Rachunek, proszę.")),
            _t("pl_t_a2_3", "Врач", "У меня болит голова.", "Boli mnie głowa.", "I have a headache.", ("Boli mnie głowa.",)),
            _t("pl_t_a2_4", "Погода", "Сегодня солнечно и тепло.", "Dziś jest słonecznie i ciepło.", "Today is sunny and warm.", ("Dziś jest słonecznie i ciepło.", "Dzisiaj jest słonecznie i ciepło.")),
            _t("pl_t_a2_5", "Почта", "Я хочу отправить посылку.", "Chcę wysłać paczkę.", "I want to send a parcel.", ("Chcę wysłać paczkę.", "Chciałbym wysłać paczkę.")),
            _t("pl_t_a2_6", "Выходные", "Вчера я ходил в кино.", "Wczoraj poszedłem do kina.", "Yesterday I went to the cinema.", ("Wczoraj poszedłem do kina.", "Wczoraj poszłam do kina.")),
        ),
        "B1": (
            _t("pl_t_b1_1", "Работа", "Мы переходим на гибридный график.", "Przechodzimy na pracę hybrydową.", "We are switching to hybrid work.", ("Przechodzimy na pracę hybrydową.", "Przechodzimy na tryb hybrydowy.")),
            _t("pl_t_b1_2", "Договор", "Когда возвращается залог?", "Kiedy zwracana jest kaucja?", "When is the deposit returned?", ("Kiedy zwracana jest kaucja?", "Kiedy oddają kaucję?")),
            _t("pl_t_b1_3", "Жалоба", "Я хочу запросить возврат средств.", "Chciałbym poprosić o zwrot kosztów.", "I would like to request a refund.", ("Chciałbym poprosić o zwrot kosztów.", "Proszę o zwrot pieniędzy.")),
            _t("pl_t_b1_4", "Команда", "Спасибо за раннюю отправку повестки.", "Dziękuję za wcześniejsze przesłanie agendy.", "Thank you for sharing the agenda early.", ("Dziękuję za wcześniejsze przesłanie agendy.", "Dzięki za przesłanie agendy.")),
            _t("pl_t_b1_5", "Условие", "Если у меня будет время, я приду.", "Jeśli będę mieć czas, przyjdę.", "If I have time, I will come.", ("Jeśli będę mieć czas, przyjdę.", "Jeśli będę miał czas, przyjdę.")),
            _t("pl_t_b1_6", "Планы", "Мы должны подтвердить дату встречи.", "Powinniśmy potwierdzić termin spotkania.", "We should confirm the meeting date.", ("Powinniśmy potwierdzić termin spotkania.", "Musimy potwierdzić termin spotkania.")),
        ),
        "B2": (
            _t("pl_t_b2_1", "Аудит", "Решение зависит от результатов аудита.", "Decyzja zależy od wyników audytu.", "The decision depends on the audit results.", ("Decyzja zależy od wyników audytu.",)),
            _t("pl_t_b2_2", "Дискуссия", "Несмотря на рост цен, продажи не упали.", "Pomimo wzrostu cen sprzedaż nie spadła.", "Despite rising prices, sales did not drop.", ("Pomimo wzrostu cen sprzedaż nie spadła.", "Mimo wzrostu cen sprzedaż nie spadła.")),
            _t("pl_t_b2_3", "Отчёт", "В отчёте обратили внимание на расходы.", "W raporcie zwrócono uwagę na koszty.", "The report highlighted the costs.", ("W raporcie zwrócono uwagę na koszty.",)),
            _t("pl_t_b2_4", "Медиа", "Стоит отделять факты от мнений.", "Warto oddzielać fakty od opinii.", "It is worth separating facts from opinions.", ("Warto oddzielać fakty od opinii.", "Warto oddzielić fakty od opinii.")),
            _t("pl_t_b2_5", "Право", "Обработка данных требует согласия.", "Przetwarzanie danych wymaga zgody.", "Data processing requires consent.", ("Przetwarzanie danych wymaga zgody.",)),
            _t("pl_t_b2_6", "Бюджет", "Нам нужно сократить лишние расходы.", "Musimy ograniczyć zbędne wydatki.", "We need to cut unnecessary expenses.", ("Musimy ograniczyć zbędne wydatki.", "Trzeba ograniczyć zbędne wydatki.")),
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
        ),
        "A2": (
            _t("es_t_a2_1", "Ресторан", "Счёт, пожалуйста.", "Poproszę rachunek.", "The bill, please.", ("La cuenta, por favor.",)),
            _t("es_t_a2_2", "Выходные", "Вчера мы ходили в музей.", "Wczoraj poszliśmy do muzeum.", "Yesterday we went to the museum.", ("Ayer fuimos al museo.",)),
            _t("es_t_a2_3", "Врач", "У меня болит горло.", "Boli mnie gardło.", "I have a sore throat.", ("Me duele la garganta.",)),
            _t("es_t_a2_4", "Транспорт", "Поезд отправляется в восемь.", "Pociąg odjeżdża o ósmej.", "The train leaves at eight.", ("El tren sale a las ocho.",)),
            _t("es_t_a2_5", "Режим", "Обычно я встаю в семь.", "Zwykle wstaję o siódmej.", "I usually get up at seven.", ("Normalmente me levanto a las siete.", "Me levanto a las siete.")),
            _t("es_t_a2_6", "Покупки", "Сколько это стоит?", "Ile to kosztuje?", "How much does this cost?", ("¿Cuánto cuesta esto?", "¿Cuánto cuesta?")),
        ),
        "B1": (
            _t("es_t_b1_1", "Надежда", "Надеюсь, завтра будет хорошая погода.", "Mam nadzieję, że jutro będzie ładna pogoda.", "I hope the weather is nice tomorrow.", ("Espero que haga buen tiempo mañana.",)),
            _t("es_t_b1_2", "Совет", "На твоём месте я бы поговорил с командой.", "Na twoim miejscu porozmawiałbym z zespołem.", "In your place, I would talk to the team.", ("En tu lugar, hablaría con el equipo.", "En tu lugar hablaría con el equipo.")),
            _t("es_t_b1_3", "Опыт", "Я работаю здесь два года.", "Pracuję tu od dwóch lat.", "I have been working here for two years.", ("Llevo dos años trabajando aquí.",)),
            _t("es_t_b1_4", "Просьба", "Закройте окно, пожалуйста.", "Proszę zamknąć okno.", "Please close the window.", ("Por favor, cierre la ventana.", "Cierre la ventana, por favor.")),
            _t("es_t_b1_5", "Процесс", "Мы сейчас проверяем договор.", "Właśnie sprawdzamy umowę.", "We are reviewing the contract right now.", ("Estamos revisando el contrato.", "Ahora mismo estamos revisando el contrato.")),
            _t("es_t_b1_6", "Новость", "Поезд только что прибыл.", "Pociąg właśnie przyjechał.", "The train has just arrived.", ("El tren acaba de llegar.",)),
        ),
        "B2": (
            _t("es_t_b2_1", "Уступка", "Несмотря на трудности, мы уложились в срок.", "Mimo trudności dotrzymaliśmy terminu.", "Despite the difficulties, we met the deadline.", ("A pesar de las dificultades, cumplimos el plazo.", "A pesar de las dificultades cumplimos el plazo.")),
            _t("es_t_b2_2", "Пассив", "Соглашение было подписано обеими сторонами.", "Umowa została podpisana przez obie strony.", "The agreement was signed by both parties.", ("El acuerdo fue firmado por ambas partes.",)),
            _t("es_t_b2_3", "Условие", "Если бы у нас было больше бюджета, мы бы расширили команду.", "Gdybyśmy mieli większy budżet, powiększylibyśmy zespół.", "If we had more budget, we would expand the team.", ("Si tuviéramos más presupuesto, ampliaríamos el equipo.",)),
            _t("es_t_b2_4", "Сроки", "К пятнице мы уже сдадим проект.", "Do piątku oddamy już projekt.", "By Friday we will have delivered the project.", ("Para el viernes ya habremos entregado el proyecto.",)),
            _t("es_t_b2_5", "Решения", "Решения принимаются на основе данных.", "Decyzje podejmuje się na podstawie danych.", "Decisions are made based on data.", ("Se toman decisiones basadas en datos.", "Las decisiones se toman con datos.")),
            _t("es_t_b2_6", "Прошлое", "Когда я пришёл, встреча уже закончилась.", "Kiedy przyszedłem, spotkanie już się skończyło.", "When I arrived, the meeting had already ended.", ("Cuando llegué, la reunión ya había terminado.",)),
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
        ),
        "A2": (
            _t("it_t_a2_1", "Ресторан", "Счёт, пожалуйста.", "Rachunek, proszę.", "The bill, please.", ("Il conto, per favore.",)),
            _t("it_t_a2_2", "Бронь", "Я хотел бы забронировать столик на двоих.", "Chciałbym zarezerwować stolik dla dwóch osób.", "I would like to book a table for two.", ("Vorrei prenotare un tavolo per due.", "Vorrei prenotare un tavolo per due persone.")),
            _t("it_t_a2_3", "Врач", "У меня болит голова со вчерашнего дня.", "Od wczoraj boli mnie głowa.", "I have had a headache since yesterday.", ("Ho mal di testa da ieri.",)),
            _t("it_t_a2_4", "Выходные", "Вчера мы ездили в Болонью.", "Wczoraj pojechaliśmy do Bolonii.", "Yesterday we went to Bologna.", ("Ieri siamo andati a Bologna.",)),
            _t("it_t_a2_5", "Покупки", "Можно примерить эту футболку?", "Czy mogę przymierzyć tę koszulkę?", "Can I try on this T-shirt?", ("Posso provare questa maglietta?",)),
            _t("it_t_a2_6", "Wi-Fi", "Какой пароль от Wi-Fi?", "Jakie jest hasło do Wi-Fi?", "What is the Wi-Fi password?", ("Qual è la password del Wi-Fi?",)),
        ),
        "B1": (
            _t("it_t_b1_1", "Совет", "На твоём месте я бы позвонил в поддержку.", "Na twoim miejscu zadzwoniłbym do wsparcia.", "In your place, I would call support.", ("Al tuo posto chiamerei l'assistenza.", "Al tuo posto, chiamerei subito l'assistenza.")),
            _t("it_t_b1_2", "Мнение", "Я думаю, что договор понятный.", "Myślę, że umowa jest jasna.", "I think the contract is clear.", ("Penso che il contratto sia chiaro.", "Penso che questo contratto sia molto chiaro.")),
            _t("it_t_b1_3", "Банк", "Я не узнаю этот платёж.", "Nie rozpoznaję tej płatności.", "I do not recognise this payment.", ("Non riconosco questo pagamento.", "Non riconosco questo addebito.")),
            _t("it_t_b1_4", "Работа", "Мы сейчас готовим презентацию.", "Teraz przygotowujemy prezentację.", "We are preparing the presentation right now.", ("Stiamo preparando la presentazione.",)),
            _t("it_t_b1_5", "Привычки", "Я стараюсь гулять каждый день.", "Staram się spacerować codziennie.", "I try to walk every day.", ("Cerco di camminare ogni giorno.",)),
            _t("it_t_b1_6", "Госуслуги", "Какие документы нужны?", "Jakie dokumenty są potrzebne?", "Which documents are needed?", ("Quali documenti servono?",)),
        ),
        "B2": (
            _t("it_t_b2_1", "Условие", "Если бы у нас было больше времени, мы бы проверили данные.", "Gdybyśmy mieli więcej czasu, sprawdzilibyśmy dane.", "If we had more time, we would check the data.", ("Se avessimo più tempo, controlleremmo i dati.", "Se avessimo più tempo controlleremmo i dati.")),
            _t("it_t_b2_2", "Уступка", "Несмотря на ограничения, мы уложились в срок.", "Mimo ograniczeń dotrzymaliśmy terminu.", "Despite the limits, we met the deadline.", ("Nonostante i limiti, abbiamo rispettato i tempi.", "Nonostante le risorse limitate, abbiamo rispettato i tempi.")),
            _t("it_t_b2_3", "Пассив", "Проект был утверждён вчера.", "Projekt został zatwierdzony wczoraj.", "The project was approved yesterday.", ("Il progetto è stato approvato ieri.",)),
            _t("it_t_b2_4", "Приватность", "Мы защищаем личные данные.", "Chronimy dane osobowe.", "We protect personal data.", ("Proteggiamo i dati personali.", "Tuteliamo i dati personali.")),
            _t("it_t_b2_5", "Экология", "Это снижает выбросы.", "To zmniejsza emisje.", "This reduces emissions.", ("Questo riduce le emissioni.", "Riduce le emissioni.")),
            _t("it_t_b2_6", "Дискуссия", "Давайте посмотрим на факты.", "Spójrzmy na fakty.", "Let's look at the facts.", ("Guardiamo i fatti.", "Vediamo i fatti.")),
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
        ),
        "A2": (
            _t("en_t_a2_1", "Weekend", "Вчера я ходил в парк.", "Wczoraj poszedłem do parku.", "Yesterday I went to the park.", ("Yesterday I went to the park.", "I went to the park yesterday.")),
            _t("en_t_a2_2", "Health", "У меня болит горло.", "Boli mnie gardło.", "I have a sore throat.", ("I have a sore throat.", "I have had a sore throat.")),
            _t("en_t_a2_3", "Transport", "Я опоздал на пересадку.", "Spóźniłem się na przesiadkę.", "I missed my connection.", ("I missed my connection.",)),
            _t("en_t_a2_4", "Restaurant", "Мы забронировали столик на двоих.", "Zarezerwowaliśmy stolik dla dwojga.", "We booked a table for two.", ("We booked a table for two.",)),
            _t("en_t_a2_5", "Pharmacy", "У меня болит голова.", "Boli mnie głowa.", "I have a headache.", ("I have a headache.", "I've got a headache.")),
            _t("en_t_a2_6", "Post", "Сколько стоит доставка?", "Ile kosztuje dostawa?", "How much is delivery?", ("How much is delivery?", "How much does delivery cost?")),
        ),
        "B1": (
            _t("en_t_b1_1", "Rental", "Когда возвращают депозит?", "Kiedy zwracana jest kaucja?", "When is the deposit returned?", ("When is the deposit returned?",)),
            _t("en_t_b1_2", "Complaint", "Я хотел бы запросить полный возврат.", "Chciałbym poprosić o pełny zwrot.", "I would like to request a full refund.", ("I would like to request a full refund.",)),
            _t("en_t_b1_3", "Work", "Нам стоит сохранить гибкий график.", "Powinniśmy zachować elastyczne godziny.", "We should keep flexible hours.", ("We should keep flexible hours.",)),
            _t("en_t_b1_4", "Events", "Пожалуйста, подтвердите участие.", "Proszę potwierdzić udział.", "Please confirm your attendance.", ("Please confirm your attendance.", "Could you confirm your attendance?")),
            _t("en_t_b1_5", "Insurance", "Я отправил все документы.", "Wysłałem wszystkie dokumenty.", "I have sent all the documents.", ("I have sent all the documents.", "I sent all the documents.")),
            _t("en_t_b1_6", "Finance", "Могу ли я изменить тариф?", "Czy mogę zmienić plan?", "Can I change my plan?", ("Can I change my plan?", "Could I change my plan?")),
        ),
        "B2": (
            _t("en_t_b2_1", "AI Ethics", "Контроль со стороны человека необходим.", "Nadzór człowieka jest niezbędny.", "Human oversight is essential.", ("Human oversight is essential.",)),
            _t("en_t_b2_2", "Audit", "Нам нужен независимый аудит.", "Potrzebujemy niezależnego audytu.", "We need an independent audit.", ("We need an independent audit.", "We require an independent audit.")),
            _t("en_t_b2_3", "Leadership", "Нам нужно оценить риски.", "Musimy ocenić ryzyko.", "We need to assess the risks.", ("We need to assess the risks.", "We should assess the risks.")),
            _t("en_t_b2_4", "Privacy", "Ваши данные надёжно защищены.", "Twoje dane są bezpiecznie chronione.", "Your data is securely protected.", ("Your data is securely protected.", "The data is securely protected.")),
            _t("en_t_b2_5", "Research", "Данные подтверждают нашу гипотезу.", "Dane potwierdzają naszą hipotezę.", "The data supports our hypothesis.", ("The data supports our hypothesis.", "The data support our hypothesis.")),
            _t("en_t_b2_6", "Condition", "Если бы мы знали раньше, мы бы сэкономили время.", "Gdybyśmy wiedzieli wcześniej, zaoszczędzilibyśmy czas.", "Had we known earlier, we would have saved time.", ("Had we known earlier, we would have saved time.", "If we had known earlier, we would have saved time.")),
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
        q_ids = [qid for qid in request.POST.getlist("question_ids") if qid in by_id]
        if not q_ids:
            q_ids = [item.id for item in pool[:5]]
        questions = [by_id[qid] for qid in q_ids]
        results = []
        for q in questions:
            raw = " ".join((request.POST.get(f"answer_{q.id}") or "").split())
            norm = _normalize(raw)
            ok = bool(norm) and any(norm == _normalize(ans) for ans in q.answers)
            if ok:
                score += 1
            results.append({
                "id": q.id,
                "tag": q.tag,
                "prompt": q.prompt.get(ui_lang, q.prompt["ru"]),
                "given": raw or "—",
                "expected": q.answers[0],
                "is_correct": ok,
            })
    else:
        questions = random.sample(pool, min(5, len(pool)))

    return render(request, "practice_translate.html", {
        "copy": drill_copy(ui_lang),
        "study_lang": study_lang,
        "lang_attr": "it" if study_lang == "it-pilot" else study_lang,
        "level": pool_level,
        "levels": levels,
        "questions": [
            {
                "id": q.id,
                "tag": q.tag,
                "prompt": q.prompt.get(ui_lang, q.prompt["ru"]),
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
