"""One practical recall prompt per supported Italian A1 activity."""
from dataclasses import dataclass

from django.utils.translation import get_language


def _localized(values):
    locale = (get_language() or "ru").split("-", 1)[0]
    return values[{"ru": 0, "pl": 1, "en": 2}.get(locale, 2)]


def phrase_controls():
    return {
        "title": _localized(("Повторение фраз", "Powtórka zwrotów", "Phrase review")),
        "save": _localized(("Сохранить фразу", "Zapisz zwrot", "Save phrase")),
        "saved": _localized(("Фраза сохранена", "Zwrot zapisany", "Phrase saved")),
    }


@dataclass(frozen=True)
class PhraseCard:
    phrase: str
    prompts: tuple[str, str, str]

    @property
    def prompt(self):
        return _localized(self.prompts)


PHRASES = {
    "typed-order": PhraseCard("Un caffè, per favore.", (
        "Один кофе, пожалуйста.", "Poproszę kawę.", "A coffee, please.",
    )),
    "cafe-takeaway": PhraseCard("Da portare via, grazie.", (
        "С собой, спасибо.", "Na wynos, dziękuję.", "To go, thank you.",
    )),
    "station-ticket-phrase": PhraseCard("Un biglietto per Firenze, per favore.", (
        "Один билет до Флоренции, пожалуйста.", "Poproszę bilet do Florencji.", "A ticket to Florence, please.",
    )),
    "station-ticket-dialogue": PhraseCard("Solo andata, grazie.", (
        "Только в одну сторону, спасибо.", "Tylko w jedną stronę, dziękuję.", "One way, thank you.",
    )),
    "market-price-phrase": PhraseCard("Quanto costa un chilo di mele?", (
        "Сколько стоит килограмм яблок?", "Ile kosztuje kilogram jabłek?", "How much does a kilo of apples cost?",
    )),
    "market-card-request": PhraseCard("Posso pagare con la carta?", (
        "Можно оплатить картой?", "Czy mogę zapłacić kartą?", "Can I pay by card?",
    )),
    "directions-museum-request": PhraseCard("Scusi, dov’è il museo?", (
        "Извините, где музей?", "Przepraszam, gdzie jest muzeum?", "Excuse me, where is the museum?",
    )),
    "hotel-breakfast-request": PhraseCard("A che ora è la colazione?", (
        "Во сколько завтрак?", "O której jest śniadanie?", "What time is breakfast?",
    )),
    "doctor-symptom-request": PhraseCard("Ho mal di testa da ieri.", (
        "У меня со вчерашнего дня болит голова.", "Od wczoraj boli mnie głowa.",
        "I’ve had a headache since yesterday.",
    )),
    "introductions-name-phrase": PhraseCard("Mi chiamo Anna e abito a Roma.", (
        "Меня зовут Анна, и я живу в Риме.", "Mam na imię Anna i mieszkam w Rzymie.",
        "My name is Anna and I live in Rome.",
    )),
    "daily-routine-time-phrase": PhraseCard("Faccio colazione alle sette.", (
        "Я завтракаю в семь.", "Jem śniadanie o siódmej.", "I have breakfast at seven.",
    )),
    "pharmacy-phrase": PhraseCard("Avete dei cerotti?", (
        "У вас есть пластыри?",
        "Czy macie plastry?",
        "Do you have any plasters?",
    )),
    "post-office-phrase": PhraseCard("Vorrei spedire un pacco.", (
        "Я хочу отправить посылку.",
        "Chcę wysłać paczkę.",
        "I’d like to send a parcel.",
    )),
    "museum-phrase": PhraseCard("Due biglietti, per favore.", (
        "Два билета, пожалуйста.",
        "Dwa bilety, proszę.",
        "Two tickets, please.",
    )),
    "home-repair-phrase": PhraseCard("Non c’è acqua calda.", (
        "Нет горячей воды.",
        "Nie ma ciepłej wody.",
        "There’s no hot water.",
    )),
    "city-bus-phrase": PhraseCard("Questo autobus va in centro?", (
        "Этот автобус идёт в центр?",
        "Czy ten autobus jedzie do centrum?",
        "Does this bus go to the centre?",
    )),
    "work-message-phrase": PhraseCard("Puoi mandarmi il file?", (
        "Можешь прислать мне файл?",
        "Możesz wysłać mi plik?",
        "Can you send me the file?",
    )),
    "supermarket-phrase": PhraseCard("Scusi, dov’è il latte?", (
        "Извините, где молоко?",
        "Przepraszam, gdzie jest mleko?",
        "Excuse me, where is the milk?",
    )),
    "weekend-weather-phrase": PhraseCard("Facciamo una passeggiata domenica?", (
        "Погуляем в воскресенье?",
        "Pójdziemy na spacer w niedzielę?",
        "Shall we go for a walk on Sunday?",
    )),
    "airport-phrase": PhraseCard("Scusi, dov’è il gate dodici?", (
        "Извините, где выход 12?",
        "Przepraszam, gdzie jest bramka 12?",
        "Excuse me, where is gate 12?",
    )),
    "italian-class-phrase": PhraseCard("Può ripetere, per favore?", (
        "Можете повторить, пожалуйста?",
        "Czy może Pan/Pani powtórzyć?",
        "Could you repeat that, please?",
    )),
    "laundromat-phrase": PhraseCard("Scusi, questa lavatrice è libera?", (
        "Извините, эта стиральная машина свободна?",
        "Przepraszam, czy ta pralka jest wolna?",
        "Excuse me, is this washer free?",
    )),
    "family-phrase": PhraseCard("Hai fratelli o sorelle?", (
        "У тебя есть братья или сёстры?",
        "Masz rodzeństwo?",
        "Do you have any brothers or sisters?",
    )),
    "lost-found-phrase": PhraseCard("Ho perso la mia borsa.", (
        "Я потерял(а) свою сумку.",
        "Zgubiłem/am swoją torbę.",
        "I lost my bag.",
    )),
    "wifi-phrase": PhraseCard("Qual è la password del Wi-Fi?", (
        "Какой пароль от Wi-Fi?",
        "Jakie jest hasło do Wi-Fi?",
        "What’s the Wi-Fi password?",
    )),
    "library-phrase": PhraseCard("Posso prendere questo libro in prestito?", (
        "Можно взять эту книгу?",
        "Czy mogę wypożyczyć tę książkę?",
        "Can I borrow this book?",
    )),
    "meeting-friends-phrase": PhraseCard("Ci vediamo al parco?", (
        "Встретимся в парке?",
        "Spotkamy się w parku?",
        "Shall we meet at the park?",
    )),
    "appointment-phrase": PhraseCard("Vorrei un appuntamento per un taglio.", (
        "Я хочу записаться на стрижку.",
        "Chcę umówić się na strzyżenie.",
        "I’d like to book a haircut.",
    )),
    "restaurant-bill": PhraseCard("Il conto, per favore.", (
        "Счёт, пожалуйста.", "Rachunek, proszę.", "The bill, please.",
    )),
    "clothes-try-on": PhraseCard("Posso provare questa maglietta?", (
        "Можно примерить эту футболку?", "Czy mogę przymierzyć tę koszulkę?", "Can I try on this T-shirt?",
    )),
}

ENGLISH_PHRASES = {
    "en-a1-cafe-phrase": PhraseCard("A coffee with milk, please.", (
        "Кофе с молоком, пожалуйста.", "Kawę z mlekiem, proszę.", "A coffee with milk, please.",
    )),
    "en-a1-directions-phrase": PhraseCard("Go straight and turn left.", (
        "Идите прямо и поверните налево.", "Proszę iść prosto i skręcić w lewo.", "Go straight and turn left.",
    )),
    "en-a1-hotel-phrase": PhraseCard("I have made a reservation.", (
        "У меня есть бронь.", "Mam rezerwację.", "I have made a reservation.",
    )),
    "en-a1-shopping-phrase": PhraseCard("Can I pay by card?", (
        "Можно оплатить картой?", "Czy mogę zapłacić kartą?", "Can I pay by card?",
    )),
    "en-a2-past-weekend-phrase": PhraseCard("Yesterday I went to the park.", (
        "Вчера я ходил в парк.", "Wczoraj poszedłem do parku.", "Yesterday I went to the park.",
    )),
    "en-a2-doctor-phrase": PhraseCard("I have had a sore throat.", (
        "У меня болит горло.", "Boli mnie gardło.", "I have had a sore throat.",
    )),
    "en-a2-train-delay-phrase": PhraseCard("I missed my connection.", (
        "Я опоздал на пересадку.", "Spóźniłem się na przesiadkę.", "I missed my connection.",
    )),
    "en-a2-restaurant-phrase": PhraseCard("We booked a table for two.", (
        "Мы забронировали столик на двоих.", "Zarezerwowaliśmy stolik dla dwóch osób.", "We booked a table for two.",
    )),
    "en-b1-interview-phrase": PhraseCard("Which projects would I lead in the team?", (
        "Какие проекты я бы вёл в команде?", "Jakie projekty prowadziłbym w zespole?", "Which projects would I lead in the team?",
    )),
    "en-b1-rental-phrase": PhraseCard("When is the deposit returned?", (
        "Когда возвращают депозит?", "Kiedy zwracana jest kaucja?", "When is the deposit returned?",
    )),
    "en-b1-complaint-phrase": PhraseCard("I would like to request a full refund.", (
        "Я хотел бы запросить полный возврат.", "Chciałbym poprosić o pełny zwrot kosztów.", "I would like to request a full refund.",
    )),
    "en-b1-hybrid-work-phrase": PhraseCard("We should keep flexible hours.", (
        "Нам стоит сохранить гибкий график.", "Powinniśmy zachować elastyczne godziny.", "We should keep flexible hours.",
    )),
    "en-b2-budget-phrase": PhraseCard("Had we known earlier, we would have saved time.", (
        "Если бы мы знали раньше, мы бы сэкономили время.", "Gdybyśmy wiedzieli wcześniej, zaoszczędzilibyśmy czas.", "Had we known earlier, we would have saved time.",
    )),
    "en-b2-ai-ethics-phrase": PhraseCard("Human oversight is essential.", (
        "Контроль со стороны человека необходим.", "Nadzór człowieka jest niezbędny.", "Human oversight is essential.",
    )),
    "en-b2-negotiation-phrase": PhraseCard("We should find terms that ensure mutual benefit.", (
        "Нам стоит найти условия для взаимной выгоды.", "Powinniśmy znaleźć warunki zapewniające obopólną korzyść.", "We should find terms that ensure mutual benefit.",
    )),
    "en-b2-sustainability-phrase": PhraseCard("Independent audits help prevent supply-chain greenwashing.", (
        "Независимые аудиты помогают предотвратить гринвошинг в цепочке поставок.", "Niezależne audyty pomagają zapobiegać greenwashingowi w łańcuchu dostaw.", "Independent audits help prevent supply-chain greenwashing.",
    )),
}


def phrases_for(course_id):
    return ENGLISH_PHRASES if course_id == "en" else PHRASES


def scheduled_phrases(rows, course_id=None):
    catalog = phrases_for(course_id) if course_id else PHRASES
    return sorted(
        ((row.due_on, key) for key in catalog
         if (row := rows.get(key)) is not None and row.completed_on and row.due_on),
        key=lambda item: item[0],
    )
