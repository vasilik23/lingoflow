"""Spanish A1-A2 reading library: curated texts, Web Speech playback, quiz & progress."""

from dataclasses import dataclass
from datetime import date
import json

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from polskiflow.auth_views import require_browser_user
from polskiflow.spanish_lessons import interface_language
from polskiflow.study_mode import active_code

READING_COOKIE = "lingoflow_es_reading"
READING_SALT = "lingoflow.es.reading.v1"
READING_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
GUEST_READING_OWNER = "guest"


@dataclass(frozen=True)
class ReadingQuestion:
    id: str
    prompt: dict[str, str]
    options: tuple[str, ...]
    correct: int
    explanation: dict[str, str]


@dataclass(frozen=True)
class SpanishReading:
    id: str
    level: str
    read_minutes: int
    title_es: str
    titles: dict[str, str]
    summaries: dict[str, str]
    paragraphs: tuple[str, ...]
    glossary: tuple[tuple[str, str, str, str], ...]
    questions: tuple[ReadingQuestion, ...]

    def localized(self, lang: str | None = None) -> dict:
        code = lang or interface_language()
        glossary_index = {"ru": 1, "pl": 2, "en": 3}.get(code, 1)
        return {
            "id": self.id,
            "level": self.level,
            "read_minutes": self.read_minutes,
            "title_es": self.title_es,
            "title": self.titles.get(code, self.titles["ru"]),
            "summary": self.summaries.get(code, self.summaries["ru"]),
            "paragraphs": self.paragraphs,
            "glossary": [
                {"term": item[0], "translation": item[glossary_index]}
                for item in self.glossary
            ],
            "questions": [
                {
                    "id": q.id,
                    "prompt": q.prompt.get(code, q.prompt["ru"]),
                    "options": q.options,
                    "correct": q.correct,
                    "explanation": q.explanation.get(code, q.explanation["ru"]),
                }
                for q in self.questions
            ],
        }


READINGS: tuple[SpanishReading, ...] = (
    SpanishReading(
        id="a1-mercado",
        level="A1",
        read_minutes=2,
        title_es="En el mercado del barrio",
        titles={
            "ru": "На районном рынке",
            "pl": "Na osiedlowym targu",
            "en": "At the neighborhood market",
        },
        summaries={
            "ru": "Покупки в субботу утром: фрукты, овощи, свежий хлеб и короткий разговор с продавцом.",
            "pl": "Sobotnie zakupy rano: owoce, warzywa, świeży chleb i krótka rozmowa ze sprzedawcą.",
            "en": "Saturday morning shopping: fruit, vegetables, fresh bread, and a short chat with the vendor.",
        },
        paragraphs=(
            "Todos los sábados por la mañana, Lucía va al mercado de su barrio. Lleva una bolsa grande de tela y una lista corta en el teléfono. Hoy necesita tomates maduros, naranjas dulces, queso fresco y una barra de pan.",
            "Primero para en el puesto de fruta. El vendedor, Carlos, siempre sonríe y saluda con energía: «¡Buenos días! ¿Qué te pongo hoy?» Lucía pide un kilo de naranjas y medio kilo de tomates para la ensalada.",
            "Después compra pan caliente en la panadería de la esquina. Todo cuesta nueve euros con cincuenta. Antes de volver a casa, toma un café con leche rápido en la barra y saluda a su vecina Marta.",
        ),
        glossary=(
            ("el mercado del barrio", "районный рынок", "osiedlowy targ", "neighborhood market"),
            ("una bolsa de tela", "тканевая сумка", "torba z materiału", "cloth bag"),
            ("tomates maduros", "спелые помидоры", "dojrzałe pomidory", "ripe tomatoes"),
            ("¿Qué te pongo?", "Что тебе подать / положить?", "Co ci podać?", "What can I get you?"),
            ("medio kilo", "полкило", "pół kilo", "half a kilo"),
            ("la esquina", "угол (улицы)", "róg (ulicy)", "street corner"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Когда Лусия ходит на рынок?",
                    "pl": "Kiedy Lucía chodzi na targ?",
                    "en": "When does Lucía go to the market?",
                },
                options=(
                    "Los sábados por la mañana",
                    "Los domingos por la tarde",
                    "Todos los lunes por la noche",
                ),
                correct=0,
                explanation={
                    "ru": "В первом предложении сказано: «Todos los sábados por la mañana» — каждую субботу утром.",
                    "pl": "Pierwsze zdanie mówi: «Todos los sábados por la mañana» — w każdą sobotę rano.",
                    "en": "The first sentence says: «Todos los sábados por la mañana» — every Saturday morning.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Сколько помидоров она покупает?",
                    "pl": "Ile pomidorów kupuje?",
                    "en": "How many tomatoes does she buy?",
                },
                options=("Un kilo", "Medio kilo", "Dos kilos"),
                correct=1,
                explanation={
                    "ru": "Лусия просит «medio kilo de tomates» — полкило помидоров для салата.",
                    "pl": "Lucía prosi o «medio kilo de tomates» — pół kilo pomidorów na sałatkę.",
                    "en": "Lucía asks for «medio kilo de tomates» — half a kilo of tomatoes for salad.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что она делает перед возвращением домой?",
                    "pl": "Co robi przed powrotem do domu?",
                    "en": "What does she do before going home?",
                },
                options=(
                    "Compra fruta otra vez",
                    "Toma un café con leche",
                    "Llama a su trabajo",
                ),
                correct=1,
                explanation={
                    "ru": "«Antes de volver a casa, toma un café con leche rápido» — выпивает кофе с молоком.",
                    "pl": "«Antes de volver a casa, toma un café con leche rápido» — pije szybką kawę z mlekiem.",
                    "en": "«Antes de volver a casa, toma un café con leche rápido» — she has a quick coffee with milk.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a1-mi-dia",
        level="A1",
        read_minutes=2,
        title_es="Un martes normal en Madrid",
        titles={
            "ru": "Обычный вторник в Мадриде",
            "pl": "Zwykły wtorek w Madrycie",
            "en": "An ordinary Tuesday in Madrid",
        },
        summaries={
            "ru": "Распорядок дня: утренний транспорт, работа в офисе, обед с коллегой и вечерний курс испанского.",
            "pl": "Plan dnia: poranny dojazd, praca w biurze, obiad z kolegą i wieczorny kurs hiszpańskiego.",
            "en": "Daily routine: morning commute, office work, lunch with a colleague, and an evening Spanish class.",
        },
        paragraphs=(
            "Me llamo David y vivo en Madrid desde hace seis meses. Los martes me levanto a las siete y media, me ducho y desayuno tostadas con aceite y café solo. A las ocho y cuarto salgo de casa y tomo el metro hasta el centro.",
            "Trabajo en una oficina pequeña cerca del parque del Retiro. Por la mañana respondo correos y tengo una reunión corta con mi equipo. A las dos como el menú del día con mi compañera Ana en un restaurante sencillo.",
            "Salgo del trabajo a las seis. Dos veces por semana voy a clase de español para practicar conversación. Cuando vuelvo a casa, preparo una cena ligera, leo diez páginas y me acuesto antes de las once.",
        ),
        glossary=(
            ("desde hace seis meses", "уже шесть месяцев", "od sześciu miesięcy", "for six months"),
            ("me levanto", "я встаю", "wstaję", "I get up"),
            ("tostadas con aceite", "тосты с оливковым маслом", "tosty z oliwą", "toast with olive oil"),
            ("una reunión corta", "короткая встреча / созвон", "krótkie spotkanie", "a short meeting"),
            ("el menú del día", "бизнес-ланч / меню дня", "zestaw dnia", "daily set lunch"),
            ("dos veces por semana", "два раза в неделю", "dwa razy w tygodniu", "twice a week"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Как Давид добирается до работы?",
                    "pl": "Jak David dojeżdża do pracy?",
                    "en": "How does David commute to work?",
                },
                options=("En autobús", "En metro", "En bicicleta"),
                correct=1,
                explanation={
                    "ru": "В первом абзаце: «tomo el metro hasta el centro» — он едет на метро.",
                    "pl": "W pierwszym akapicie: «tomo el metro hasta el centro» — jedzie metrem.",
                    "en": "In the first paragraph: «tomo el metro hasta el centro» — he takes the metro.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Во сколько он обедает с Аной?",
                    "pl": "O której godzinie je obiad z Aną?",
                    "en": "What time does he have lunch with Ana?",
                },
                options=("A la una", "A las dos", "A las tres y media"),
                correct=1,
                explanation={
                    "ru": "«A las dos como el menú del día con mi compañera Ana» — в два часа.",
                    "pl": "«A las dos como el menú del día con mi compañera Ana» — o drugiej.",
                    "en": "«A las dos como el menú del día con mi compañera Ana» — at two o'clock.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Зачем он ходит на занятия вечером?",
                    "pl": "Po co chodzi wieczorem na zajęcia?",
                    "en": "Why does he go to class in the evening?",
                },
                options=(
                    "Para practicar conversación en español",
                    "Para cocinar con amigos",
                    "Para preparar un examen de matemáticas",
                ),
                correct=0,
                explanation={
                    "ru": "«Voy a clase de español para practicar conversación» — чтобы практиковать разговорный испанский.",
                    "pl": "«Voy a clase de español para practicar conversación» — aby ćwiczyć konwersację po hiszpańsku.",
                    "en": "«Voy a clase de español para practicar conversación» — to practise Spanish conversation.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a2-fin-de-semana",
        level="A2",
        read_minutes=3,
        title_es="Un fin de semana en Valencia",
        titles={
            "ru": "Выходные в Валенсии",
            "pl": "Weekend w Walencji",
            "en": "A weekend in Valencia",
        },
        summaries={
            "ru": "Поездка на поезде к морю, прогулка по старому городу и небольшая задержка обратного рейса.",
            "pl": "Podróż pociągiem nad morze, spacer po starym mieście i drobne opóźnienie pociągu powrotnego.",
            "en": "A train trip to the coast, a walk through the old town, and a minor delay on the return train.",
        },
        paragraphs=(
            "El viernes pasado cogimos el tren rápido a Valencia para desconectar del trabajo. El viaje duró menos de dos horas y, cuando llegamos, hacía sol y veinte grados. Dejamos las mochilas en un hostal cerca del centro y salimos a pasear sin prisa.",
            "El sábado por la mañana visitamos el mercado central y probamos una horchata fría. Luego caminamos hasta la playa de la Malvarrosa. Aunque el agua estaba un poco fresca, mucha gente jugaba al voleibol o leía en la arena. Al mediodía comimos una paella riquísima en una terraza.",
            "El domingo por la tarde tuvimos un pequeño imprevisto: nuestro tren de vuelta salió con cuarenta minutos de retraso por una avería en la vía. Por suerte, la cafetería de la estación estaba abierta y aprovechamos para repasar las fotos del viaje.",
        ),
        glossary=(
            ("desconectar del trabajo", "отключиться от работы", "oderwać się od pracy", "switch off from work"),
            ("sin prisa", "не спеша", "bez pośpiechu", "without rushing"),
            ("un pequeño imprevisto", "небольшая неожиданность", "drobna niespodzianka / komplikacja", "a minor unexpected snag"),
            ("con retraso", "с опозданием / задержкой", "z opóźnieniem", "delayed / late"),
            ("una avería", "поломка / неисправность", "awaria", "a breakdown / fault"),
            ("aprovechar para", "воспользоваться случаем, чтобы", "skorzystać z okazji, żeby", "take the chance to"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Сколько длилась поездка на поезде в Валенсию?",
                    "pl": "Ile trwała podróż pociągiem do Walencji?",
                    "en": "How long did the train ride to Valencia take?",
                },
                options=(
                    "Más de cuatro horas",
                    "Menos de dos horas",
                    "Exactamente tres horas",
                ),
                correct=1,
                explanation={
                    "ru": "В тексте указано: «El viaje duró menos de dos horas» — меньше двух часов.",
                    "pl": "W tekście czytamy: «El viaje duró menos de dos horas» — mniej niż dwie godziny.",
                    "en": "The text states: «El viaje duró menos de dos horas» — less than two hours.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Почему обратный поезд задержался?",
                    "pl": "Dlaczego pociąg powrotny był opóźniony?",
                    "en": "Why was the return train delayed?",
                },
                options=(
                    "Por una tormenta fuerte",
                    "Porque perdieron los billetes",
                    "Por una avería en la vía",
                ),
                correct=2,
                explanation={
                    "ru": "«Salió con cuarenta minutos de retraso por una avería en la vía» — из-за неисправности на путях.",
                    "pl": "«Salió con cuarenta minutos de retraso por una avería en la vía» — z powodu awarii na torach.",
                    "en": "«Salió con cuarenta minutos de retraso por una avería en la vía» — because of a track fault.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Чем они занялись во время ожидания на вокзале?",
                    "pl": "Czym się zajęli podczas czekania na dworcu?",
                    "en": "What did they do while waiting at the station?",
                },
                options=(
                    "Repasaron las fotos del viaje en la cafetería",
                    "Volvieron al hostal a dormir",
                    "Fueron otra vez a la playa",
                ),
                correct=0,
                explanation={
                    "ru": "В последнем предложении: в кафе на вокзале они пересмотрели фотографии поездки.",
                    "pl": "W ostatnim zdaniu: w kawiarni na dworcu przejrzeli zdjęcia z wyjazdu.",
                    "en": "In the last sentence: they looked through their trip photos in the station café.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a2-piso-nuevo",
        level="A2",
        read_minutes=3,
        title_es="Cambiar de piso",
        titles={
            "ru": "Переезд в новую квартиру",
            "pl": "Przeprowadzka do nowego mieszkania",
            "en": "Moving to a new apartment",
        },
        summaries={
            "ru": "Просмотр квартиры, разговор с хозяйкой о счетах и районе, а также планы на переезд.",
            "pl": "Oglądanie mieszkania, rozmowa z właścicielką o rachunkach i okolicy oraz plany przeprowadzki.",
            "en": "Viewing an apartment, asking the landlady about bills and the neighborhood, and planning the move.",
        },
        paragraphs=(
            "Después de dos años compartiendo piso cerca de la universidad, Sofía decidió buscar un estudio más tranquilo. Durante tres semanas vio varios anuncios, pero casi todos eran muy caros o estaban lejos del transporte público.",
            "Ayer visitó un piso pequeño en un tercer piso con ascensor. Tiene mucha luz natural, una cocina equipada y un balcón que da a un patio interior silencioso. La propietaria le explicó que el agua y la comunidad están incluidas en el alquiler, pero la electricidad se paga aparte.",
            "A Sofía le gustó mucho el barrio porque hay una biblioteca, una farmacia y una parada de autobús a cinco minutos andando. Esta tarde va a firmar el contrato y el próximo sábado recogerá las llaves para empezar la mudanza.",
        ),
        glossary=(
            ("compartir piso", "снимать квартиру с соседями", "dzielić mieszkanie", "share an apartment"),
            ("un anuncio", "объявление", "ogłoszenie", "a listing / ad"),
            ("con ascensor", "с лифтом", "z windą", "with an elevator"),
            ("un patio interior", "внутренний двор", "wewnętrzne podwórko", "an inner courtyard"),
            ("se paga aparte", "оплачивается отдельно", "płaci się osobno", "paid separately"),
            ("la mudanza", "переезд", "przeprowadzka", "the move"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Какие расходы НЕ входят в арендную плату?",
                    "pl": "Który koszt NIE jest wliczony w czynsz?",
                    "en": "Which expense is NOT included in the rent?",
                },
                options=("El agua", "La comunidad", "La electricidad"),
                correct=2,
                explanation={
                    "ru": "«El agua y la comunidad están incluidas…, pero la electricidad se paga aparte» — электричество оплачивается отдельно.",
                    "pl": "«El agua y la comunidad están incluidas…, pero la electricidad se paga aparte» — prąd płaci się osobno.",
                    "en": "«El agua y la comunidad están incluidas…, pero la electricidad se paga aparte» — electricity is paid separately.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Куда выходит балкон новой квартиры?",
                    "pl": "Na co wychodzi balkon nowego mieszkania?",
                    "en": "What does the new apartment's balcony overlook?",
                },
                options=(
                    "A una avenida con mucho tráfico",
                    "A un patio interior silencioso",
                    "A una estación de tren",
                ),
                correct=1,
                explanation={
                    "ru": "«Un balcón que da a un patio interior silencioso» — на тихий внутренний двор.",
                    "pl": "«Un balcón que da a un patio interior silencioso» — na ciche wewnętrzne podwórko.",
                    "en": "«Un balcón que da a un patio interior silencioso» — a quiet inner courtyard.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Когда София заберёт ключи?",
                    "pl": "Kiedy Sofía odbierze klucze?",
                    "en": "When will Sofía pick up the keys?",
                },
                options=(
                    "Esta tarde",
                    "El próximo sábado",
                    "Dentro de tres semanas",
                ),
                correct=1,
                explanation={
                    "ru": "Сегодня днём она подписывает договор, а ключи заберёт «el próximo sábado» — в следующую субботу.",
                    "pl": "Dziś po południu podpisuje umowę, a klucze odbierze «el próximo sábado» — w przyszłą sobotę.",
                    "en": "She signs the contract this afternoon and picks up the keys «el próximo sábado» — next Saturday.",
                },
            ),
        ),
    ),
)

BY_ID: dict[str, SpanishReading] = {item.id: item for item in READINGS}
LEVELS: tuple[str, ...] = ("A1", "A2")

COPY = {
    "ru": {
        "section_title": "Чтение A1–A2",
        "section_summary": "Короткие тексты на испанском с озвучкой, словарём и проверкой понимания.",
        "open_library": "Открыть библиотеку чтения",
        "library_title": "Чтение на испанском",
        "library_lead": "Читай короткие бытовые тексты уровня A1–A2, слушай произношение и проверяй понимание.",
        "back_to_learn": "К урокам испанского",
        "back_to_library": "Ко всем текстам",
        "all_levels": "Все уровни",
        "level_filter": "Уровень чтения",
        "minutes": "мин",
        "completed_badge": "Прочитано",
        "progress": "Прочитано {completed} из {total}",
        "open_text": "Читать текст",
        "listen": "Слушать текст",
        "stop": "Остановить",
        "speed_normal": "1×",
        "speed_slow": "0.85×",
        "speech_unavailable": "Озвучка браузера недоступна на этом устройстве.",
        "glossary_title": "Словарь к тексту",
        "quiz_title": "Проверка понимания",
        "quiz_hint": "Выбери по одному ответу на каждый вопрос, чтобы закрепить текст.",
        "check_answers": "Проверить ответы",
        "retry": "Пройти ещё раз",
        "score_passed": "Отлично! Верно {correct} из {total}. Текст отмечен как прочитанный.",
        "score_retry": "Верно {correct} из {total}. Загляни в текст и словарь и попробуй ещё раз.",
        "missing_answers": "Ответь на все вопросы, чтобы проверить понимание.",
        "correct_label": "Верно",
        "wrong_label": "Правильный ответ:",
        "next_reading": "Следующий текст",
        "card_cta_done": "Перечитать",
    },
    "pl": {
        "section_title": "Czytanie A1–A2",
        "section_summary": "Krótkie teksty po hiszpańsku z odsłuchem, słowniczkiem i sprawdzianem zrozumienia.",
        "open_library": "Otwórz bibliotekę czytania",
        "library_title": "Czytanie po hiszpańsku",
        "library_lead": "Czytaj krótkie codzienne teksty na poziomie A1–A2, słuchaj wymowy i sprawdzaj zrozumienie.",
        "back_to_learn": "Wróć do lekcji hiszpańskiego",
        "back_to_library": "Wszystkie teksty",
        "all_levels": "Wszystkie poziomy",
        "level_filter": "Poziom czytania",
        "minutes": "min",
        "completed_badge": "Przeczytano",
        "progress": "Przeczytano {completed} z {total}",
        "open_text": "Czytaj tekst",
        "listen": "Posłuchaj tekstu",
        "stop": "Zatrzymaj",
        "speed_normal": "1×",
        "speed_slow": "0.85×",
        "speech_unavailable": "Synteza mowy w przeglądarce jest niedostępna na tym urządzeniu.",
        "glossary_title": "Słowniczek do tekstu",
        "quiz_title": "Sprawdzenie zrozumienia",
        "quiz_hint": "Wybierz po jednej odpowiedzi na każde pytanie, aby utrwalić tekst.",
        "check_answers": "Sprawdź odpowiedzi",
        "retry": "Spróbuj ponownie",
        "score_passed": "Świetnie! Poprawne odpowiedzi: {correct} z {total}. Tekst zapisany jako przeczytany.",
        "score_retry": "Poprawne odpowiedzi: {correct} z {total}. Sprawdź tekst i słowniczek i spróbuj ponownie.",
        "missing_answers": "Odpowiedz na wszystkie pytania, aby sprawdzić zrozumienie.",
        "correct_label": "Dobrze",
        "wrong_label": "Poprawna odpowiedź:",
        "next_reading": "Następny tekst",
        "card_cta_done": "Przeczytaj ponownie",
    },
    "en": {
        "section_title": "Reading A1–A2",
        "section_summary": "Short Spanish texts with audio playback, glossary, and comprehension checks.",
        "open_library": "Open reading library",
        "library_title": "Spanish reading",
        "library_lead": "Read short everyday A1–A2 texts, listen to pronunciation, and check your comprehension.",
        "back_to_learn": "Back to Spanish lessons",
        "back_to_library": "All texts",
        "all_levels": "All levels",
        "level_filter": "Reading level",
        "minutes": "min",
        "completed_badge": "Read",
        "progress": "Read {completed} of {total}",
        "open_text": "Read text",
        "listen": "Listen to text",
        "stop": "Stop",
        "speed_normal": "1×",
        "speed_slow": "0.85×",
        "speech_unavailable": "Browser speech playback is unavailable on this device.",
        "glossary_title": "Text glossary",
        "quiz_title": "Comprehension check",
        "quiz_hint": "Choose one answer for each question to reinforce the text.",
        "check_answers": "Check answers",
        "retry": "Try again",
        "score_passed": "Great job! {correct} of {total} correct. Marked as read.",
        "score_retry": "{correct} of {total} correct. Review the text and glossary and try again.",
        "missing_answers": "Answer all questions to check your understanding.",
        "correct_label": "Correct",
        "wrong_label": "Correct answer:",
        "next_reading": "Next text",
        "card_cta_done": "Read again",
    },
}


def _copy() -> dict[str, str]:
    return COPY.get(interface_language(), COPY["ru"])


def reading_storage_key(reading_id: str) -> str:
    return f"read-{reading_id}"


def _valid_storage_keys() -> set[str]:
    return {reading_storage_key(item.id) for item in READINGS}


def _parse_day(value) -> date | None:
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _owner_key(request) -> str:
    if getattr(request, "supabase_user", None):
        from polskiflow.spanish_pilot import _owner_key as pilot_owner_key

        return pilot_owner_key(request)
    return GUEST_READING_OWNER


def _cookie_name(owner_key: str) -> str:
    return f"{READING_COOKIE}_{owner_key[:24]}"


def _read_local(request, owner_key: str) -> dict[str, date]:
    raw = request.get_signed_cookie(
        _cookie_name(owner_key),
        default="",
        salt=READING_SALT,
        max_age=READING_COOKIE_MAX_AGE,
    )
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    owner = payload.get("owner")
    if not isinstance(owner, str) or not constant_time_compare(owner, owner_key):
        return {}
    done = payload.get("done")
    if not isinstance(done, dict):
        return {}
    valid = _valid_storage_keys()
    result = {}
    for key, day_raw in done.items():
        if key in valid and (parsed := _parse_day(day_raw)):
            result[key] = parsed
    return result


def _write_local(response, owner_key: str, completed_map: dict[str, date]):
    payload = {
        "owner": owner_key,
        "done": {key: day.isoformat() for key, day in sorted(completed_map.items())},
    }
    response.set_signed_cookie(
        _cookie_name(owner_key),
        json.dumps(payload, separators=(",", ":")),
        salt=READING_SALT,
        max_age=READING_COOKIE_MAX_AGE,
        path="/",
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )
    return response


def _load_remote_rows(request) -> dict | None:
    cached = getattr(request, "_es_study_rows", None)
    if cached is not None:
        return cached
    if not getattr(request, "supabase_user", None):
        return None
    from polskiflow.spanish_pilot import _store_key
    from polskiflow.study_review_store import load_study_rows

    key = _store_key(request)
    if not key:
        return None
    rows = load_study_rows(*key)
    if rows is not None:
        request._es_study_rows = rows
    return rows


def completed_reading_ids(request, remote=None) -> set[str]:
    owner_key = _owner_key(request)
    done_keys = set(_read_local(request, owner_key))
    rows = remote if remote is not None else _load_remote_rows(request)
    if rows:
        valid = _valid_storage_keys()
        for storage_key, row in rows.items():
            if storage_key in valid and getattr(row, "completed_on", None) is not None:
                done_keys.add(storage_key)
    return {item.id for item in READINGS if reading_storage_key(item.id) in done_keys}


def learn_reading_summary(request, remote=None) -> dict | None:
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return None
    copy = _copy()
    done = completed_reading_ids(request, remote=remote)
    total = len(READINGS)
    completed = len(done)
    return {
        "title": copy["section_title"],
        "summary": copy["section_summary"],
        "cta": copy["open_library"],
        "progress": copy["progress"].format(completed=completed, total=total),
        "completed": completed,
        "total": total,
        "url": reverse("spanish-reading-library"),
    }


@never_cache
@require_browser_user
@require_safe
def spanish_reading_library(request):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        raise Http404
    if active_code(request.supabase_user) != "es":
        return redirect("learn-hub")
    selected_level = request.GET.get("level", "").strip().upper()
    if selected_level not in LEVELS:
        selected_level = ""
    copy = _copy()
    done_ids = completed_reading_ids(request)
    items = []
    for reading in READINGS:
        if selected_level and reading.level != selected_level:
            continue
        loc = reading.localized()
        items.append({
            **loc,
            "completed": reading.id in done_ids,
            "url": reverse("spanish-reading-detail", kwargs={"reading_id": reading.id}),
        })
    return render(request, "spanish_reading_library.html", {
        "copy": copy,
        "levels": LEVELS,
        "selected_level": selected_level,
        "readings": items,
        "completed_count": len(done_ids),
        "total_count": len(READINGS),
        "progress_label": copy["progress"].format(completed=len(done_ids), total=len(READINGS)),
        "back_url": reverse("learn-hub"),
        "navigation_section_override": "learn",
    })


@never_cache
@require_browser_user
@require_http_methods(["GET", "HEAD", "POST"])
def spanish_reading_detail(request, reading_id):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        raise Http404
    if active_code(request.supabase_user) != "es":
        return redirect("learn-hub")
    reading = BY_ID.get(reading_id)
    if not reading:
        raise Http404

    copy = _copy()
    localized = reading.localized()
    done_ids = completed_reading_ids(request)
    completed = reading.id in done_ids

    submitted = False
    missing_answers = False
    passed = False
    correct_count = 0
    selected_answers: dict[str, int] = {}
    results: list[dict] = []
    local_done_to_write = None

    if request.method == "POST":
        submitted = True
        for question in localized["questions"]:
            raw = request.POST.get(f"q_{question['id']}", "").strip()
            try:
                choice = int(raw)
            except (TypeError, ValueError):
                choice = -1
            if 0 <= choice < len(question["options"]):
                selected_answers[question["id"]] = choice
        if len(selected_answers) < len(localized["questions"]):
            missing_answers = True
        else:
            for question in localized["questions"]:
                choice = selected_answers[question["id"]]
                is_correct = choice == question["correct"]
                if is_correct:
                    correct_count += 1
                results.append({
                    **question,
                    "selected": choice,
                    "is_correct": is_correct,
                    "correct_text": question["options"][question["correct"]],
                })
            passed = correct_count >= max(1, len(localized["questions"]) - 1)
            if passed:
                storage_key = reading_storage_key(reading.id)
                today = timezone.localdate()
                owner_key = _owner_key(request)
                local_done = _read_local(request, owner_key)
                local_done[storage_key] = local_done.get(storage_key) or today
                local_done_to_write = (owner_key, local_done)
                from polskiflow.spanish_pilot import _store_key
                from polskiflow.study_review_store import finish_study_lesson

                key = _store_key(request)
                if key:
                    finish_study_lesson(*key, storage_key, today)
                completed = True

    index = next(i for i, item in enumerate(READINGS) if item.id == reading.id)
    next_reading = READINGS[index + 1] if index + 1 < len(READINGS) else None
    next_reading_data = None
    if next_reading:
        next_loc = next_reading.localized()
        next_reading_data = {
            "title": next_loc["title"],
            "title_es": next_loc["title_es"],
            "level": next_reading.level,
            "url": reverse("spanish-reading-detail", kwargs={"reading_id": next_reading.id}),
        }

    score_banner = ""
    if submitted and not missing_answers:
        template_key = "score_passed" if passed else "score_retry"
        score_banner = copy[template_key].format(
            correct=correct_count, total=len(localized["questions"])
        )

    response = render(request, "spanish_reading_detail.html", {
        "copy": copy,
        "reading": localized,
        "completed": completed,
        "submitted": submitted,
        "missing_answers": missing_answers,
        "passed": passed,
        "score_banner": score_banner,
        "selected_answers": selected_answers,
        "results": results,
        "next_reading": next_reading_data,
        "library_url": reverse("spanish-reading-library"),
        "learn_url": reverse("learn-hub"),
        "navigation_section_override": "learn",
    })
    if local_done_to_write is not None:
        _write_local(response, *local_done_to_write)
    return response
