"""Spanish A1-A2 reading library: curated texts, Web Speech playback, quiz & progress."""

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
import json
from pathlib import Path
import re
from urllib.parse import urlencode

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from polskiflow.domain.course_rules import SPANISH_WEB_RULES
from polskiflow.audio_cdn import audio_static_url
from polskiflow.auth_views import require_browser_user
from polskiflow.course_navigation import origin_label, reading_origin, reading_query
from polskiflow.spanish_lessons import interface_language
from polskiflow.study_mode import active_code

READING_AUDIO_MANIFEST = (
    Path(__file__).resolve().parent
    / "learning/static/polskiflow/audio/spanish/reading/manifest.json"
)


@lru_cache(maxsize=1)
def _reading_audio_manifest() -> dict:
    if not READING_AUDIO_MANIFEST.is_file():
        return {}
    try:
        return json.loads(READING_AUDIO_MANIFEST.read_text(encoding="utf-8")).get("readings", {})
    except (OSError, ValueError, AttributeError):
        return {}


def reading_audio_urls(reading_id: str) -> dict[str, str]:
    entry = _reading_audio_manifest().get(reading_id)
    if not isinstance(entry, dict):
        return {}
    clips = entry.get("clips") or {}
    urls: dict[str, str] = {}
    for speed in ("normal", "slow"):
        clip = clips.get(speed)
        if not isinstance(clip, dict) or not clip.get("file"):
            continue
        version = str(clip.get("sha256") or "")[:12] or None
        urls[speed] = audio_static_url(
            f"polskiflow/audio/spanish/reading/{clip['file']}",
            version=version,
        )
    return urls if "normal" in urls and "slow" in urls else {}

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


def _annotate_paragraph(text: str, glossary: list[dict]) -> list[dict]:
    """Split a Spanish paragraph into plain text and clickable glossary segments."""
    if not glossary:
        return [{"text": text}]
    entries = sorted(
        [(item["term"], item["translation"]) for item in glossary if item.get("term")],
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    if not entries:
        return [{"text": text}]
    lookup = {term.casefold(): (term, tr) for term, tr in entries}
    pattern = re.compile(
        r"(?<!\w)(" + "|".join(re.escape(term) for term, _ in entries) + r")(?!\w)",
        re.IGNORECASE | re.UNICODE,
    )
    segments: list[dict] = []
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            segments.append({"text": text[pos:match.start()]})
        matched = match.group(0)
        term, translation = lookup.get(matched.casefold(), (matched, ""))
        segments.append({"text": matched, "term": term, "translation": translation})
        pos = match.end()
    if pos < len(text):
        segments.append({"text": text[pos:]})
    return segments or [{"text": text}]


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
        glossary_list = [
            {"term": item[0], "translation": item[glossary_index]}
            for item in self.glossary
        ]
        return {
            "id": self.id,
            "level": self.level,
            "read_minutes": self.read_minutes,
            "title_es": self.title_es,
            "title": self.titles.get(code, self.titles["ru"]),
            "summary": self.summaries.get(code, self.summaries["ru"]),
            "paragraphs": self.paragraphs,
            "annotated_paragraphs": [_annotate_paragraph(p, glossary_list) for p in self.paragraphs],
            "glossary": glossary_list,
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
        id="a1-en-el-cafe",
        level="A1",
        read_minutes=2,
        title_es="Desayuno en la cafetería",
        titles={
            "ru": "Завтрак в кафе",
            "pl": "Śniadanie w kawiarni",
            "en": "Breakfast at the café",
        },
        summaries={
            "ru": "Утренний заказ кофе с тостом и оплата в маленьком испанском кафе.",
            "pl": "Poranne zamówienie kawy z tostem i płatność w małej hiszpańskiej kawiarni.",
            "en": "Ordering morning coffee and toast and paying at a small Spanish café.",
        },
        paragraphs=(
            "Cada mañana voy a la cafetería de la esquina antes del trabajo. El camarero se llama Luis y siempre es muy amable.",
            "Hoy pido un café con leche, un zumo de naranja y una tostada con tomate. Todo llega en cinco minutos y huele muy bien.",
            "Cuando termino, pido la cuenta. Son cuatro euros con cincuenta. Pago con tarjeta, doy las gracias y salgo hacia el metro.",
        ),
        glossary=(
            ("la esquina", "угол (улицы)", "róg (ulicy)", "street corner"),
            ("el camarero", "официант", "kelner", "waiter"),
            ("un zumo de naranja", "апельсиновый сок", "sok pomarańczowy", "orange juice"),
            ("una tostada con tomate", "тост с томатом", "tost z pomidorem", "toast with tomato"),
            ("la cuenta", "счёт", "rachunek", "the bill"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Что автор заказывает на завтрак?",
                    "pl": "Co autor zamawia na śniadanie?",
                    "en": "What does the author order for breakfast?",
                },
                options=(
                    "Café con leche, zumo de naranja y tostada con tomate",
                    "Té verde y un bocadillo de queso",
                    "Solo un café solo",
                ),
                correct=0,
                explanation={
                    "ru": "Во втором абзаце: «pido un café con leche, un zumo de naranja y una tostada con tomate».",
                    "pl": "W drugim akapicie: «pido un café con leche, un zumo de naranja y una tostada con tomate».",
                    "en": "In the second paragraph: «pido un café con leche, un zumo de naranja y una tostada con tomate».",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Сколько стоит завтрак?",
                    "pl": "Ile kosztuje śniadanie?",
                    "en": "How much does breakfast cost?",
                },
                options=("Tres euros", "Cuatro euros con cincuenta", "Seis euros"),
                correct=1,
                explanation={
                    "ru": "В тексте указано: «Son cuatro euros con cincuenta» (4,50 евро).",
                    "pl": "W tekście podano: «Son cuatro euros con cincuenta» (4,50 euro).",
                    "en": "The text states: «Son cuatro euros con cincuenta» (€4.50).",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Как автор оплачивает счёт?",
                    "pl": "Jak autor płaci rachunek?",
                    "en": "How does the author pay the bill?",
                },
                options=("En efectivo", "Con tarjeta", "Por transferencia"),
                correct=1,
                explanation={
                    "ru": "«Pago con tarjeta» — автор платит банковской картой.",
                    "pl": "«Pago con tarjeta» — autor płaci kartą.",
                    "en": "«Pago con tarjeta» — the author pays by card.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a1-mi-familia",
        level="A1",
        read_minutes=2,
        title_es="Mi familia y nuestra casa",
        titles={
            "ru": "Моя семья и наш дом",
            "pl": "Moja rodzina i nasz dom",
            "en": "My family and our home",
        },
        summaries={
            "ru": "Короткий рассказ о родителях, сестре и уютной квартире рядом с парком.",
            "pl": "Krótka opowieść o rodzicach, siostrze i przytulnym mieszkaniu obok parku.",
            "en": "A short story about parents, a sister, and a cosy flat near a park.",
        },
        paragraphs=(
            "Me llamo Sofía y vivo en Sevilla con mis padres y mi hermana menor, Clara. Nuestro piso no es muy grande, pero tiene mucha luz.",
            "Mi madre es profesora en un colegio cercano y mi padre trabaja en una oficina. Clara estudia en la universidad y vuelve a casa por la tarde.",
            "Los domingos comemos todos juntos en el salón y luego damos un paseo por el parque con nuestro perro, Coco.",
        ),
        glossary=(
            ("hermana menor", "младшая сестра", "młodsza siostra", "younger sister"),
            ("el piso", "квартира", "mieszkanie", "flat / apartment"),
            ("tiene mucha luz", "очень светлая", "ma dużo światła", "gets lots of light"),
            ("el salón", "гостиная", "salon", "living room"),
            ("dar un paseo", "прогуляться", "pójść na spacer", "to go for a walk"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Где живёт София?",
                    "pl": "Gdzie mieszka Sofía?",
                    "en": "Where does Sofía live?",
                },
                options=("En Madrid", "En Sevilla", "En Bilbao"),
                correct=1,
                explanation={
                    "ru": "В первом предложении: «Me llamo Sofía y vivo en Sevilla».",
                    "pl": "W pierwszym zdaniu: «Me llamo Sofía y vivo en Sevilla».",
                    "en": "In the first sentence: «Me llamo Sofía y vivo en Sevilla».",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Кем работает мама Софии?",
                    "pl": "Kim z zawodu jest mama Sofíi?",
                    "en": "What is Sofía's mother's job?",
                },
                options=("Es médica", "Es profesora", "Es cocinera"),
                correct=1,
                explanation={
                    "ru": "«Mi madre es profesora en un colegio cercano» — она учительница.",
                    "pl": "«Mi madre es profesora en un colegio cercano» — jest nauczycielką.",
                    "en": "«Mi madre es profesora en un colegio cercano» — she is a teacher.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что семья делает по воскресеньям после обеда?",
                    "pl": "Co rodzina robi w niedziele po obiedzie?",
                    "en": "What does the family do on Sundays after lunch?",
                },
                options=(
                    "Da un paseo por el parque con su perro",
                    "Va al cine en el centro",
                    "Viaja en tren a la playa",
                ),
                correct=0,
                explanation={
                    "ru": "«Luego damos un paseo por el parque con nuestro perro, Coco» — идут гулять в парк с собакой.",
                    "pl": "«Luego damos un paseo por el parque con nuestro perro, Coco» — idą na spacer do parku z psem.",
                    "en": "«Luego damos un paseo por el parque con nuestro perro, Coco» — they walk in the park with their dog.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a1-en-el-hotel",
        level="A1",
        read_minutes=2,
        title_es="Llegada al hotel",
        titles={
            "ru": "Заселение в отель",
            "pl": "Przyjazd do hotelu",
            "en": "Arriving at the hotel",
        },
        summaries={
            "ru": "Регистрация на ресепшене, получение ключа и вопросы о Wi-Fi и завтраке.",
            "pl": "Zameldowanie na recepcji, odbiór klucza i pytania o Wi-Fi oraz śniadanie.",
            "en": "Checking in at reception, getting the key, and asking about Wi-Fi and breakfast.",
        },
        paragraphs=(
            "Llego al hotel a las cinco de la tarde con mi maleta. En la recepción digo mi nombre y enseño el pasaporte.",
            "La recepcionista me da la llave de la habitación trescientos diez, en la tercera planta. También me escribe la clave del wifi en un papel.",
            "Pregunto a qué hora es el desayuno. Me responde que el comedor abre de siete y media a diez. Subo en el ascensor para descansar un poco.",
        ),
        glossary=(
            ("la maleta", "чемодан", "walizka", "suitcase"),
            ("enseñar el pasaporte", "показать паспорт", "pokazać paszport", "to show the passport"),
            ("la tercera planta", "третий этаж", "trzecie piętro", "third floor"),
            ("la clave del wifi", "пароль от Wi-Fi", "hasło do Wi-Fi", "Wi-Fi password"),
            ("el ascensor", "лифт", "winda", "lift / elevator"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "На каком этаже находится номер?",
                    "pl": "Na którym piętrze znajduje się pokój?",
                    "en": "Which floor is the room on?",
                },
                options=("En la primera planta", "En la segunda planta", "En la tercera planta"),
                correct=2,
                explanation={
                    "ru": "«Habitación trescientos diez, en la tercera planta» — на третьем этаже.",
                    "pl": "«Habitación trescientos diez, en la tercera planta» — na trzecim piętrze.",
                    "en": "«Habitación trescientos diez, en la tercera planta» — on the third floor.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Во сколько открывается столовая на завтрак?",
                    "pl": "O której otwiera się jadalnia na śniadanie?",
                    "en": "When does the dining room open for breakfast?",
                },
                options=("A las siete y media", "A las ocho y media", "A las nueve"),
                correct=0,
                explanation={
                    "ru": "«El comedor abre de siete y media a diez» — с 7:30 до 10:00.",
                    "pl": "«El comedor abre de siete y media a diez» — od 7:30 do 10:00.",
                    "en": "«El comedor abre de siete y media a diez» — from 7:30 to 10:00.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что ещё записывает администратор на листке?",
                    "pl": "Co jeszcze zapisuje recepcjonistka na kartce?",
                    "en": "What else does the receptionist write on a piece of paper?",
                },
                options=("El mapa del metro", "La clave del wifi", "El precio del taxi"),
                correct=1,
                explanation={
                    "ru": "«Me escribe la clave del wifi en un papel» — пароль от Wi-Fi.",
                    "pl": "«Me escribe la clave del wifi en un papel» — hasło do Wi-Fi.",
                    "en": "«Me escribe la clave del wifi en un papel» — the Wi-Fi password.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a1-el-metro",
        level="A1",
        read_minutes=2,
        title_es="Un viaje en metro",
        titles={
            "ru": "Поездка на метро",
            "pl": "Przejazd metrem",
            "en": "A trip on the metro",
        },
        summaries={
            "ru": "Покупка проездного на 10 поездок, пересадка и путь до музея в центре.",
            "pl": "Zakup biletu na 10 przejazdów, przesiadka i dojazd do muzeum w centrum.",
            "en": "Buying a 10-trip card, changing lines, and reaching a central museum.",
        },
        paragraphs=(
            "Hoy quiero visitar el museo del centro. Bajo a la estación de metro cerca de mi casa y compro una tarjeta de diez viajes en la máquina.",
            "Tomo la línea azul durante cuatro paradas. Luego cambio a la línea roja en la estación Sol. Hay bastante gente, pero el tren llega rápido.",
            "Salgo a la calle y camino dos minutos recto. El museo está justo a la derecha, delante de una plaza muy bonita.",
        ),
        glossary=(
            ("tarjeta de diez viajes", "проездной на 10 поездок", "bilet na 10 przejazdów", "10-trip travel card"),
            ("cuatro paradas", "четыре остановки", "cztery przystanki", "four stops"),
            ("cambiar de línea", "сделать пересадку на другую линию", "przesiąść się na inną linię", "to change lines"),
            ("todo recto", "прямо", "prosto", "straight ahead"),
            ("a la derecha", "справа / направо", "po prawej / w prawo", "on the right"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Какой билет покупает автор в автомате?",
                    "pl": "Jaki bilet kupuje autor w automacie?",
                    "en": "Which ticket does the author buy from the machine?",
                },
                options=("Un billete sencillo", "Una tarjeta de diez viajes", "Un abono anual"),
                correct=1,
                explanation={
                    "ru": "«Compro una tarjeta de diez viajes en la máquina» — карту на 10 поездок.",
                    "pl": "«Compro una tarjeta de diez viajes en la máquina» — kartę na 10 przejazdów.",
                    "en": "«Compro una tarjeta de diez viajes en la máquina» — a 10-trip card.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "На какой станции автор пересаживается на красную линию?",
                    "pl": "Na której stacji autor przesiada się na czerwoną linię?",
                    "en": "At which station does the author change to the red line?",
                },
                options=("En Sol", "En Atocha", "En Retiro"),
                correct=0,
                explanation={
                    "ru": "«Cambio a la línea roja en la estación Sol» — на станции Sol.",
                    "pl": "«Cambio a la línea roja en la estación Sol» — na stacji Sol.",
                    "en": "«Cambio a la línea roja en la estación Sol» — at Sol station.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Где находится музей после выхода из метро?",
                    "pl": "Gdzie znajduje się muzeum po wyjściu z metra?",
                    "en": "Where is the museum after leaving the metro?",
                },
                options=("A la izquierda", "A la derecha, delante de una plaza", "Detrás del aeropuerto"),
                correct=1,
                explanation={
                    "ru": "«El museo está justo a la derecha, delante de una plaza» — справа, напротив площади.",
                    "pl": "«El museo está justo a la derecha, delante de una plaza» — po prawej, naprzeciwko placu.",
                    "en": "«El museo está justo a la derecha, delante de una plaza» — on the right, opposite a square.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a1-el-tiempo",
        level="A1",
        read_minutes=2,
        title_es="Un sábado de sol",
        titles={
            "ru": "Солнечная суббота",
            "pl": "Słoneczna sobota",
            "en": "A sunny Saturday",
        },
        summaries={
            "ru": "Планы друзей на тёплый выходной: прогулка в парке, обед на террасе и кино.",
            "pl": "Plany przyjaciół na ciepły weekend: spacer w parku, obiad na tarasie i kino.",
            "en": "Friends' plans for a warm day off: a park walk, lunch on a terrace, and cinema.",
        },
        paragraphs=(
            "Hoy es sábado y hace un tiempo estupendo. Hace sol, el cielo está azul y no hace nada de viento.",
            "Por la mañana quedo con mi amigo Mateo en el parque. Caminamos una hora y tomamos un café frío en una terraza.",
            "Por la noche refresca un poco, así que llevo una chaqueta ligera. Vamos al cine a las ocho para ver una comedia española.",
        ),
        glossary=(
            ("hace un tiempo estupendo", "стоит замечательная погода", "jest wspaniała pogoda", "the weather is great"),
            ("quedar con un amigo", "встретиться с другом", "umówić się z przyjacielem", "to meet up with a friend"),
            ("una terraza", "летняя веранда / терраса", "ogródek / taras", "outdoor terrace"),
            ("refresca un poco", "немного свежеет / прохладнее", "robi się trochę chłodniej", "it cools down a bit"),
            ("una chaqueta ligera", "лёгкая куртка", "lekka kurtka", "a light jacket"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Какая погода утром в субботу?",
                    "pl": "Jaka jest pogoda w sobotę rano?",
                    "en": "What is the weather like on Saturday morning?",
                },
                options=("Llueve mucho", "Hace sol y no hace viento", "Hace mucho frío y nieva"),
                correct=1,
                explanation={
                    "ru": "«Hace sol, el cielo está azul y no hace nada de viento» — солнечно и без ветра.",
                    "pl": "«Hace sol, el cielo está azul y no hace nada de viento» — słonecznie i bez wiatru.",
                    "en": "«Hace sol, el cielo está azul y no hace nada de viento» — sunny with no wind.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Почему автор берёт с собой лёгкую куртку?",
                    "pl": "Dlaczego autor bierze ze sobą lekką kurtkę?",
                    "en": "Why does the author bring a light jacket?",
                },
                options=("Porque por la noche refresca un poco", "Porque va a la montaña", "Porque trabaja en una oficina fría"),
                correct=0,
                explanation={
                    "ru": "«Por la noche refresca un poco, así que llevo una chaqueta ligera» — вечером становится прохладнее.",
                    "pl": "«Por la noche refresca un poco, así que llevo una chaqueta ligera» — wieczorem robi się chłodniej.",
                    "en": "«Por la noche refresca un poco, así que llevo una chaqueta ligera» — it cools down in the evening.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Во сколько друзья идут в кино?",
                    "pl": "O której godzinie przyjaciele idą do kina?",
                    "en": "What time do the friends go to the cinema?",
                },
                options=("A las seis", "A las ocho", "A las diez"),
                correct=1,
                explanation={
                    "ru": "«Vamos al cine a las ocho» — в восемь вечера.",
                    "pl": "«Vamos al cine a las ocho» — o ósmej wieczorem.",
                    "en": "«Vamos al cine a las ocho» — at eight o'clock.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a1-la-farmacia",
        level="A1",
        read_minutes=2,
        title_es="En la farmacia del barrio",
        titles={
            "ru": "В аптеке у дома",
            "pl": "W osiedlowej aptece",
            "en": "At the neighborhood pharmacy",
        },
        summaries={
            "ru": "Простой визит в аптеку за таблетками от головной боли и советы фармацевта.",
            "pl": "Prosta wizyta w aptece po tabletki na ból głowy i rady farmaceuty.",
            "en": "A simple pharmacy visit for headache tablets and the pharmacist's advice.",
        },
        paragraphs=(
            "Hoy me duele un poco la cabeza después de trabajar todo el día con el ordenador. Voy a la farmacia que está al lado de mi casa.",
            "Le digo a la farmacéutica que necesito algo suave para el dolor de cabeza. Ella me recomienda unas pastillas y me explica cómo tomarlas.",
            "Tengo que tomar una pastilla con un vaso de agua después de cenar y descansar bien. Le doy las gracias y pago seis euros.",
        ),
        glossary=(
            ("me duele la cabeza", "у меня болит голова", "boli mnie głowa", "I have a headache"),
            ("el ordenador", "компьютер", "komputer", "computer"),
            ("algo suave", "что-нибудь лёгкое / мягкое", "coś łagodnego", "something mild"),
            ("un vaso de agua", "стакан воды", "szklanka wody", "a glass of water"),
            ("después de cenar", "после ужина", "po kolacji", "after dinner"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Почему автор идёт в аптеку?",
                    "pl": "Dlaczego autor idzie do apteki?",
                    "en": "Why does the author go to the pharmacy?",
                },
                options=("Porque le duele la cabeza", "Porque tiene tos", "Porque necesita crema solar"),
                correct=0,
                explanation={
                    "ru": "«Hoy me duele un poco la cabeza» — у автора болит голова.",
                    "pl": "«Hoy me duele un poco la cabeza» — autora boli głowa.",
                    "en": "«Hoy me duele un poco la cabeza» — the author has a headache.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Когда нужно принять таблетку?",
                    "pl": "Kiedy należy wziąć tabletkę?",
                    "en": "When should the tablet be taken?",
                },
                options=("Antes del desayuno", "Después de cenar con un vaso de agua", "Por la mañana sin agua"),
                correct=1,
                explanation={
                    "ru": "«Tomar una pastilla con un vaso de agua después de cenar» — после ужина со стаканом воды.",
                    "pl": "«Tomar una pastilla con un vaso de agua después de cenar» — po kolacji ze szklanką wody.",
                    "en": "«Tomar una pastilla con un vaso de agua después de cenar» — after dinner with a glass of water.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Сколько стоят таблетки?",
                    "pl": "Ile kosztują tabletki?",
                    "en": "How much do the tablets cost?",
                },
                options=("Cuatro euros", "Seis euros", "Diez euros"),
                correct=1,
                explanation={
                    "ru": "«Pago seis euros» — шесть евро.",
                    "pl": "«Pago seis euros» — sześć euro.",
                    "en": "«Pago seis euros» — six euros.",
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
    SpanishReading(
        id="a2-consulta-medica",
        level="A2",
        read_minutes=3,
        title_es="Una visita al centro de salud",
        titles={
            "ru": "Визит в поликлинику",
            "pl": "Wizyta w przychodni",
            "en": "A visit to the health clinic",
        },
        summaries={
            "ru": "Приём у врача: описание симптомов, рекомендации по лечению и получение рецепта.",
            "pl": "Wizyta u lekarza: opis objawów, zalecenia i odbiór recepty.",
            "en": "A doctor's appointment: describing symptoms, treatment advice, and getting a prescription.",
        },
        paragraphs=(
            "Desde el lunes por la noche, Elena tenía dolor de cabeza, tos seca y un poco de fiebre. Como el miércoles seguía cansada, pidió cita por teléfono en el centro de salud de su barrio. Le dieron hora para las once menos cuarto.",
            "En la consulta, el médico le preguntó cuándo habían empezado los síntomas y si tenía alguna alergia a medicamentos. Después le tomó la temperatura y le revisó la garganta. Le explicó que era un resfriado fuerte, pero que no necesitaba antibióticos.",
            "Al final le dio una receta para un jarabe y le recomendó beber mucha agua caliente y descansar al menos dos días en casa. Elena pasó por la farmacia de al lado antes de volver a su piso.",
        ),
        glossary=(
            ("pedir cita", "записаться на приём", "umówić wizytę", "make an appointment"),
            ("tos seca", "сухой кашель", "suchy kaszel", "dry cough"),
            ("tomar la temperatura", "измерить температуру", "zmierzyć temperaturę", "take one's temperature"),
            ("un resfriado fuerte", "сильная простуда", "silne przeziębienie", "a bad cold"),
            ("una receta", "рецепт (от врача)", "recepta", "a prescription"),
            ("un jarabe", "сироп (от кашля)", "syrop", "a syrup"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Как Елена записалась к врачу?",
                    "pl": "Jak Elena umówiła wizytę u lekarza?",
                    "en": "How did Elena book her appointment?",
                },
                options=(
                    "Por correo electrónico",
                    "Por teléfono",
                    "En persona el lunes",
                ),
                correct=1,
                explanation={
                    "ru": "В первом абзаце: «pidió cita por teléfono» — она записалась по телефону.",
                    "pl": "W pierwszym akapicie: «pidió cita por teléfono» — umówiła się telefonicznie.",
                    "en": "In the first paragraph: «pidió cita por teléfono» — she booked by phone.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Что сказал врач о лечении?",
                    "pl": "Co lekarz powiedział o leczeniu?",
                    "en": "What did the doctor say about treatment?",
                },
                options=(
                    "Que necesita antibióticos una semana",
                    "Que no necesita antibióticos, solo jarabe y descanso",
                    "Que debe ir al hospital esa noche",
                ),
                correct=1,
                explanation={
                    "ru": "Врач объяснил, что антибиотики не нужны — достаточно сиропа, тёплого питья и двух дней отдыха.",
                    "pl": "Lekarz wyjaśnił, że antybiotyki nie są potrzebne — wystarczy syrop, ciepła woda i odpoczynek.",
                    "en": "The doctor explained she did not need antibiotics, just cough syrup, warm water, and rest.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Куда Елена зашла перед возвращением домой?",
                    "pl": "Dokąd Elena wstąpiła przed powrotem do domu?",
                    "en": "Where did Elena stop before going home?",
                },
                options=(
                    "Por la farmacia de al lado",
                    "Por la oficina",
                    "Por el supermercado",
                ),
                correct=0,
                explanation={
                    "ru": "«Pasó por la farmacia de al lado antes de volver a su piso» — зашла в соседнюю аптеку.",
                    "pl": "«Pasó por la farmacia de al lado antes de volver a su piso» — wstąpiła do apteki obok.",
                    "en": "«Pasó por la farmacia de al lado antes de volver a su piso» — she stopped at the pharmacy next door.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a2-trabajo-remoto",
        level="A2",
        read_minutes=3,
        title_es="Trabajar desde casa los lunes",
        titles={
            "ru": "Удалённая работа по понедельникам",
            "pl": "Praca zdalna w poniedziałki",
            "en": "Working from home on Mondays",
        },
        summaries={
            "ru": "Утренний созвон с командой, распределение задач на неделю и короткая прогулка в обед.",
            "pl": "Poranne spotkanie z zespołem, podział zadań na tydzień i krótki spacer w przerwie.",
            "en": "A morning team call, dividing tasks for the week, and a short walk at lunchtime.",
        },
        paragraphs=(
            "En la empresa de Mateo el equipo puede teletrabajar dos días por semana. A él le gusta trabajar desde casa los lunes porque ahorra casi una hora de transporte y empieza la semana con más calma.",
            "A las nueve en punto se conecta a la videollamada con sus compañeros de Barcelona y Bilbao. Durante quince minutos revisan las tareas urgentes y deciden quién prepara la presentación para el cliente del jueves. Después, Mateo silencia las notificaciones del chat para concentrarse.",
            "A la una hace una pausa de media hora, calienta la comida y sale a caminar diez minutos por el parque cercano. Dice que ese pequeño descanso le ayuda a terminar la tarde con energía.",
        ),
        glossary=(
            ("teletrabajar", "работать удалённо", "pracować zdalnie", "work remotely"),
            ("ahorrar tiempo", "экономить время", "oszczędzać czas", "save time"),
            ("la videollamada", "видеозвонок / созвон", "wideorozmowa", "video call"),
            ("tareas urgentes", "срочные задачи", "pilne zadania", "urgent tasks"),
            ("silenciar notificaciones", "отключить уведомления", "wyciszyć powiadomienia", "mute notifications"),
            ("hacer una pausa", "сделать перерыв", "zrobić przerwę", "take a break"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Почему Матео любит работать из дома по понедельникам?",
                    "pl": "Dlaczego Mateo lubi pracować z domu w poniedziałki?",
                    "en": "Why does Mateo like working from home on Mondays?",
                },
                options=(
                    "Porque ahorra casi una hora de transporte",
                    "Porque los lunes no tiene reuniones",
                    "Porque la oficina está cerrada",
                ),
                correct=0,
                explanation={
                    "ru": "«Ahorra casi una hora de transporte y empieza la semana con más calma» — экономит почти час на дороге.",
                    "pl": "«Ahorra casi una hora de transporte» — oszczędza prawie godzinę na dojazdach.",
                    "en": "«Ahorra casi una hora de transporte» — he saves nearly an hour of commuting.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Что он делает после утреннего созвона, чтобы сосредоточиться?",
                    "pl": "Co robi po porannej wideorozmowie, żeby się skupić?",
                    "en": "What does he do after the morning call to focus?",
                },
                options=(
                    "Apaga el ordenador",
                    "Silencia las notificaciones del chat",
                    "Llama por teléfono al cliente",
                ),
                correct=1,
                explanation={
                    "ru": "«Silencia las notificaciones del chat para concentrarse» — отключает уведомления в чате.",
                    "pl": "«Silencia las notificaciones del chat para concentrarse» — wycisza powiadomienia na czacie.",
                    "en": "«Silencia las notificaciones del chat para concentrarse» — he mutes chat notifications.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что Матео делает в обеденный перерыв?",
                    "pl": "Co Mateo robi w przerwie obiadowej?",
                    "en": "What does Mateo do during his lunch break?",
                },
                options=(
                    "Come en casa y camina diez minutos por el parque",
                    "Va al gimnasio durante una hora",
                    "Se reúne con sus compañeros en la oficina",
                ),
                correct=0,
                explanation={
                    "ru": "Он разогревает обед и выходит на десятиминутную прогулку в ближайший парк.",
                    "pl": "Odgrzewa obiad i wychodzi na dziesięciominutowy spacer do pobliskiego parku.",
                    "en": "He heats up lunch and walks for ten minutes in the nearby park.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a2-cena-amigos",
        level="A2",
        read_minutes=3,
        title_es="Una cena improvisada en Sevilla",
        titles={
            "ru": "Импровизированный ужин в Севилье",
            "pl": "Spontaniczna kolacja w Sewilli",
            "en": "An impromptu dinner in Seville",
        },
        summaries={
            "ru": "Встреча друзей в центре города, бронирование столика и заказ тапас на компанию.",
            "pl": "Spotkanie znajomych w centrum miasta, rezerwacja stolika i zamawianie tapas.",
            "en": "Meeting friends downtown, reserving a table, and ordering tapas to share.",
        },
        paragraphs=(
            "El jueves por la tarde, Javier recibió un mensaje de sus amigos de la universidad: estaban de paso por Sevilla y querían verse para cenar. Como era casi las ocho, Javier llamó a un bar de tapas cerca de la catedral para preguntar si quedaba una mesa libre para cuatro personas.",
            "El camarero les reservó una mesa en la terraza a las nueve y media. Cuando llegaron, pidieron salmorejo, tortilla de patatas, pimientos asados y una jarra de agua fría. Todo estaba recién hecho y compartieron los platos en el centro de la mesa.",
            "Hablaron durante dos horas sobre sus nuevos trabajos y planes de verano. Al pedir la cuenta, dividieron el total entre los cuatro y quedaron en repetir el encuentro en otoño.",
        ),
        glossary=(
            ("estar de paso", "быть проездом", "być przejazdem", "be passing through"),
            ("quedar libre", "оставаться свободным", "zostać wolnym", "remain available"),
            ("recién hecho", "свежеприготовленный", "świeżo zrobiony", "freshly made"),
            ("compartir platos", "делить блюда на всех", "dzielić się daniami", "share dishes"),
            ("pedir la cuenta", "попросить счёт", "poprosić o rachunek", "ask for the bill"),
            ("dividir el total", "разделить сумму", "podzielić rachunek", "split the total"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Для скольких человек Хавьер забронировал столик?",
                    "pl": "Dla ilu osób Javier zarezerwował stolik?",
                    "en": "For how many people did Javier reserve a table?",
                },
                options=("Para dos personas", "Para cuatro personas", "Para seis personas"),
                correct=1,
                explanation={
                    "ru": "Он спросил о столике «para cuatro personas» — на четверых.",
                    "pl": "Zapytał o stolik «para cuatro personas» — dla czterech osób.",
                    "en": "He asked for a table «para cuatro personas» — for four people.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Где им накрыли столик?",
                    "pl": "Gdzie dostali stolik?",
                    "en": "Where was their table?",
                },
                options=("En la terraza", "En la barra interior", "En el segundo piso"),
                correct=0,
                explanation={
                    "ru": "«El camarero les reservó una mesa en la terraza» — на террасе.",
                    "pl": "«El camarero les reservó una mesa en la terraza» — na tarasie.",
                    "en": "«El camarero les reservó una mesa en la terraza» — on the terrace.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Как друзья оплатили ужин?",
                    "pl": "Jak znajomi zapłacili za kolację?",
                    "en": "How did the friends pay for dinner?",
                },
                options=(
                    "Javier pagó todo",
                    "Dividieron el total entre los cuatro",
                    "Cada uno pagó solo su bebida",
                ),
                correct=1,
                explanation={
                    "ru": "«Dividieron el total entre los cuatro» — разделили счёт поровну на четверых.",
                    "pl": "«Dividieron el total entre los cuatro» — podzielili rachunek na cztery osoby.",
                    "en": "«Dividieron el total entre los cuatro» — they split the total four ways.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a2-curso-cocina",
        level="A2",
        read_minutes=3,
        title_es="Apuntarse a un taller de cocina",
        titles={
            "ru": "Запись на кулинарный мастер-класс",
            "pl": "Zapisy na warsztaty kulinarne",
            "en": "Signing up for a cooking workshop",
        },
        summaries={
            "ru": "Выбор вечернего курса, уточнение расписания и ингредиентов, первое занятие в группе.",
            "pl": "Wybór wieczornego kursu, ustalenie grafiku i składników oraz pierwsze zajęcia w grupie.",
            "en": "Choosing an evening class, checking the schedule and ingredients, and the first group session.",
        },
        paragraphs=(
            "Este mes, Clara quería aprender a preparar platos mediterráneos sencillos y decidió apuntarse a un taller de cocina en el centro cultural. Antes de pagar la matrícula, escribió a la escuela para preguntar si los ingredientes estaban incluidos en el precio.",
            "Le contestaron que el taller cuesta cuarenta euros, dura tres sábados seguidos e incluye todos los productos y un cuaderno con recetas. Solo tenía que llevar un delantal propio y un recipiente para llevarse a casa lo que cocinara.",
            "En la primera clase había ocho alumnos de distintas edades. Prepararon gazpacho andaluz y berenjenas al horno. Clara lo pasó tan bien que ya está pensando en inscribirse en el taller de repostería del próximo mes.",
        ),
        glossary=(
            ("apuntarse a", "записаться на", "zapisać się na", "sign up for"),
            ("la matrícula", "регистрационный взнос / запись", "opłata wpisowa", "enrollment / fee"),
            ("tres sábados seguidos", "три субботы подряд", "trzy soboty z rzędu", "three Saturdays in a row"),
            ("un delantal", "фартук", "fartuch", "an apron"),
            ("un recipiente", "контейнер / ёмкость", "pojemnik", "a container"),
            ("repostería", "выпечка / кондитерское дело", "cukiernictwo / wypieki", "baking / pastry"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Что Кларе нужно было принести с собой на занятие?",
                    "pl": "Co Clara musiała przynieść ze sobą na zajęcia?",
                    "en": "What did Clara need to bring to class?",
                },
                options=(
                    "Todas las verduras y el aceite",
                    "Un delantal propio y un recipiente",
                    "Solo un cuaderno vacío",
                ),
                correct=1,
                explanation={
                    "ru": "Продукты включены, а с собой нужно было принести свой фартук и контейнер («un delantal propio y un recipiente»).",
                    "pl": "Składniki były w cenie, a zabrać należało własny fartuch i pojemnik.",
                    "en": "Ingredients were included; she only had to bring her own apron and a container.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Сколько длится кулинарный мастер-класс?",
                    "pl": "Ile trwają warsztaty kulinarne?",
                    "en": "How long does the cooking workshop last?",
                },
                options=("Un solo domingo", "Tres sábados seguidos", "Dos meses completos"),
                correct=1,
                explanation={
                    "ru": "«Dura tres sábados seguidos» — три субботы подряд.",
                    "pl": "«Dura tres sábados seguidos» — trzy soboty z rzędu.",
                    "en": "«Dura tres sábados seguidos» — three Saturdays in a row.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что они приготовили на первом занятии?",
                    "pl": "Co przygotowali na pierwszych zajęciach?",
                    "en": "What did they cook in the first class?",
                },
                options=(
                    "Paella de marisco y flan",
                    "Gazpacho andaluz y berenjenas al horno",
                    "Tortilla de patatas y pan",
                ),
                correct=1,
                explanation={
                    "ru": "В последнем абзаце: «Prepararon gazpacho andaluz y berenjenas al horno».",
                    "pl": "W ostatnim akapicie: «Prepararon gazpacho andaluz y berenjenas al horno».",
                    "en": "In the last paragraph: «Prepararon gazpacho andaluz y berenjenas al horno».",
                },
            ),
        ),
    ),
    SpanishReading(
        id="a2-recoger-paquete",
        level="A2",
        read_minutes=3,
        title_es="Recoger un paquete en otra tienda",
        titles={
            "ru": "Забрать посылку в другом магазине",
            "pl": "Odbiór paczki w innym sklepie",
            "en": "Picking up a package at a different shop",
        },
        summaries={
            "ru": "В уведомлении изменился адрес. Узнай, куда идти, когда открыт магазин и что показать при получении.",
            "pl": "Adres w powiadomieniu się zmienił. Sprawdź, dokąd pójść, kiedy sklep jest otwarty i co pokazać przy odbiorze.",
            "en": "The pickup address has changed. Find out where to go, when the shop is open, and what to show at pickup.",
        },
        paragraphs=(
            "El jueves, a la hora de comer, Lucía recibió un mensaje: su paquete ya estaba listo para recoger. Normalmente lo recoge en la papelería de su calle, pero esta semana la papelería está cerrada. Esta vez el paquete llegó a una tienda que está enfrente de la estación.",
            "Lucía pensaba ir a las dos, pero leyó el horario: la tienda abre de nueve a una y de cuatro a siete. El último día para recogerlo era el viernes. Como el viernes iba a estar fuera de la ciudad, fue el jueves a las cinco, al salir del trabajo.",
            "En la tienda, el dependiente le pidió el código de recogida. Lucía le enseñó el mensaje en el móvil y salió con su paquete en menos de cinco minutos.",
        ),
        glossary=(
            ("recoger un paquete", "забрать посылку", "odebrać paczkę", "pick up a package"),
            ("la papelería", "магазин канцтоваров", "sklep papierniczy", "stationery shop"),
            ("enfrente de la estación", "напротив станции", "naprzeciwko stacji", "across from the station"),
            ("el horario", "часы работы", "godziny otwarcia", "opening hours"),
            ("al salir del trabajo", "после работы", "po wyjściu z pracy", "when leaving work"),
            ("el código de recogida", "код получения", "kod odbioru", "pickup code"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Где в этот раз была посылка?",
                    "pl": "Gdzie tym razem była paczka?",
                    "en": "Where was the package this time?",
                },
                options=(
                    "En la papelería de su calle",
                    "En una tienda enfrente de la estación",
                    "En una oficina dentro de la estación",
                ),
                correct=1,
                explanation={
                    "ru": "Обычный магазин канцтоваров был закрыт. В уведомлении был указан другой магазин, напротив станции.",
                    "pl": "Sklep papierniczy był zamknięty. Paczka trafiła do sklepu naprzeciwko stacji.",
                    "en": "The usual stationery shop was closed. The package went to a shop across from the station.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Почему Лусия не могла забрать посылку в два часа?",
                    "pl": "Dlaczego Lucía nie mogła odebrać paczki o drugiej po południu?",
                    "en": "Why couldn't Lucía pick up the package at 2 p.m.?",
                },
                options=(
                    "La tienda estaba cerrada a esa hora",
                    "El paquete no llegaba hasta el viernes",
                    "El mensaje no tenía el código",
                ),
                correct=0,
                explanation={
                    "ru": "Магазин закрывается в час и снова открывается в четыре. Два часа попадают в перерыв.",
                    "pl": "Sklep zamyka się o pierwszej i otwiera ponownie o czwartej. O drugiej trwa przerwa.",
                    "en": "The shop closes at one and reopens at four, so it was closed at two.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что Лусия показала сотруднику, чтобы получить посылку?",
                    "pl": "Co Lucía pokazała pracownikowi, żeby odebrać paczkę?",
                    "en": "What did Lucía show the clerk to get the package?",
                },
                options=(
                    "Una foto de la tienda",
                    "El horario de la estación",
                    "El mensaje con el código de recogida",
                ),
                correct=2,
                explanation={
                    "ru": "Сотрудник попросил код получения, и Лусия показала сообщение на телефоне.",
                    "pl": "Pracownik poprosił o kod odbioru, a Lucía pokazała wiadomość na telefonie.",
                    "en": "The clerk asked for the pickup code, and Lucía showed the message on her phone.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-cambio-profesional",
        level="B1",
        read_minutes=4,
        title_es="Cambiar de sector a los treinta",
        titles={
            "ru": "Смена профессии в тридцать лет",
            "pl": "Zmiana branży po trzydziestce",
            "en": "Switching careers at thirty",
        },
        summaries={
            "ru": "История переобучения, сомнения перед сменой сферы и первые шаги на новой работе.",
            "pl": "Historia przebranżowienia, wątpliwości przed zmianą sektora i pierwsze kroki w nowej pracy.",
            "en": "A story of retraining, doubts before switching fields, and first steps in a new role.",
        },
        paragraphs=(
            "Durante siete años, Alberto trabajó en una agencia de viajes organizando rutas para grupos internacionales. Aunque le gustaba el trato con la gente, sentía que su trabajo se había vuelto demasiado rutinario y que apenas aprendía habilidades nuevas. Después de pensarlo varios meses, decidió formarse en análisis de datos.",
            "Al principio le costó compaginar las clases nocturnas con su jornada laboral. Sin embargo, comprobó que su experiencia previa tratando con clientes y resolviendo imprevistos le servía más de lo que esperaba. Cuando presentó su proyecto final, una empresa tecnológica le ofreció unas prácticas remuneradas.",
            "Hoy lleva medio año en su nuevo puesto y reconoce que el cambio le dio miedo, pero mereció la pena. A quienes dudan en dar ese paso, suele aconsejarles que prueben primero con un curso corto antes de dejar su empleo actual.",
        ),
        glossary=(
            ("el trato con la gente", "общение с людьми", "kontakt z ludźmi", "dealing with people"),
            ("volverse rutinario", "стать рутинным", "stać się rutynowym", "become routine"),
            ("compaginar", "совмещать", "godzić / łączyć", "juggle / balance"),
            ("prácticas remuneradas", "оплачиваемая стажировка", "płatny staż", "paid internship"),
            ("merecer la pena", "стоить того", "być wartym zachodu", "be worth it"),
            ("dar ese paso", "сделать этот шаг", "zrobić ten krok", "take that step"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Почему Альберто решил сменить профессию?",
                    "pl": "Dlaczego Alberto postanowił zmienić branżę?",
                    "en": "Why did Alberto decide to switch careers?",
                },
                options=(
                    "Porque su trabajo se había vuelto rutinario y aprendía poco",
                    "Porque cerró la agencia de viajes donde trabajaba",
                    "Porque quería mudarse a otro país inmediatamente",
                ),
                correct=0,
                explanation={
                    "ru": "В первом абзаце: работа стала слишком рутинной и он почти не осваивал новых навыков.",
                    "pl": "W pierwszym akapicie: praca stała się zbyt rutynowa i nie uczył się nowych umiejętności.",
                    "en": "In the first paragraph: his job had become too routine and he was barely learning new skills.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Как ему помог прошлый опыт в агентстве?",
                    "pl": "Jak pomogło mu wcześniejsze doświadczenie w agencji?",
                    "en": "How did his previous agency experience help him?",
                },
                options=(
                    "Le permitió evitar el proyecto final del curso",
                    "Le sirvió para tratar con clientes y resolver imprevistos",
                    "Le dio un puesto directivo desde el primer día",
                ),
                correct=1,
                explanation={
                    "ru": "Опыт общения с клиентами и решения неожиданных проблем оказался очень полезным.",
                    "pl": "Doświadczenie w kontakcie z klientami i rozwiązywaniu niespodzianek okazało się bardzo przydatne.",
                    "en": "His experience dealing with clients and handling unexpected issues proved very useful.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что Альберто советует тем, кто сомневается?",
                    "pl": "Co Alberto radzi osobom, które się wahają?",
                    "en": "What does Alberto advise people who hesitate?",
                },
                options=(
                    "Dejar el empleo actual sin avisar",
                    "Probar primero con un curso corto antes de dejar el trabajo",
                    "Esperar diez años antes de estudiar algo nuevo",
                ),
                correct=1,
                explanation={
                    "ru": "Он советует сначала попробовать короткий курс, прежде чем уходить с текущей работы.",
                    "pl": "Radzi najpierw spróbować krótkiego kursu przed rezygnacją z obecnej pracy.",
                    "en": "He advises trying a short course first before leaving one’s current job.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-ciudad-sostenible",
        level="B1",
        read_minutes=4,
        title_es="Moverse en bicicleta por la ciudad",
        titles={
            "ru": "На велосипеде по городу",
            "pl": "Rowerem po mieście",
            "en": "Getting around the city by bike",
        },
        summaries={
            "ru": "Аргументы за и против велодорожек, безопасность и изменение городских привычек.",
            "pl": "Argumenty za i przeciw ścieżkom rowerowym, bezpieczeństwo i zmiana miejskich nawyków.",
            "en": "Pros and cons of bike lanes, safety, and shifting urban commuting habits.",
        },
        paragraphs=(
            "En los últimos años, muchas ciudades españolas han ampliado su red de carriles bici y han puesto en marcha servicios públicos de alquiler. Para quienes viven a menos de cinco kilómetros del trabajo, la bicicleta suele ser más rápida y económica que el coche en hora punta.",
            "No obstante, el debate sigue abierto. Algunos conductores se quejan de que reducir un carril aumenta los atascos, mientras que varios ciclistas reclaman intersecciones mejor señalizadas y aparcamientos seguros cerca de las estaciones de metro y tren.",
            "Los expertos en movilidad coinciden en que ningún medio de transporte sustituye por completo a los demás. La clave está en combinar transporte público fiable, aceras amplias y carriles seguros para que cada vecino pueda elegir la opción más práctica según el día.",
        ),
        glossary=(
            ("el carril bici", "велодорожка", "ścieżka rowerowa", "bike lane"),
            ("poner en marcha", "запустить (проект / сервис)", "uruchomić", "launch / roll out"),
            ("en hora punta", "в час пик", "w godzinach szczytu", "at rush hour"),
            ("los atascos", "пробки на дорогах", "korki drogowe", "traffic jams"),
            ("reclamar", "требовать / добиваться", "domagać się", "demand / call for"),
            ("coincidir en que", "сходиться во мнении, что", "zgadzać się, że", "agree that"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Для кого велосипед чаще всего быстрее машины в час пик?",
                    "pl": "Dla kogo rower bywa szybszy niż samochód w godzinach szczytu?",
                    "en": "For whom is cycling often faster than driving at rush hour?",
                },
                options=(
                    "Para quienes viven a menos de cinco kilómetros del trabajo",
                    "Solo para quienes viven fuera de la ciudad",
                    "Únicamente los domingos por la mañana",
                ),
                correct=0,
                explanation={
                    "ru": "В первом абзаце: для тех, кто живёт менее чем в пяти километрах от работы.",
                    "pl": "W pierwszym akapicie: dla osób mieszkających mniej niż pięć kilometrów od pracy.",
                    "en": "In the first paragraph: for people living less than five kilometers from work.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Чего требуют велосипедисты в тексте?",
                    "pl": "Czego domagają się rowerzyści w tekście?",
                    "en": "What are cyclists calling for in the text?",
                },
                options=(
                    "Prohibir el transporte público en el centro",
                    "Intersecciones mejor señalizadas y aparcamientos seguros",
                    "Carriles exclusivos en las autopistas",
                ),
                correct=1,
                explanation={
                    "ru": "«Reclaman intersecciones mejor señalizadas y aparcamientos seguros cerca de las estaciones».",
                    "pl": "«Reclaman intersecciones mejor señalizadas y aparcamientos seguros» — lepiej oznakowanych skrzyżowań i bezpiecznych parkingów.",
                    "en": "They call for better-marked intersections and secure bike parking near stations.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "В чём сходятся эксперты по мобильности?",
                    "pl": "W czym zgadzają się eksperci ds. mobilności?",
                    "en": "What do mobility experts agree on?",
                },
                options=(
                    "En que la bicicleta sustituirá por completo al metro",
                    "En que conviene combinar transporte público, aceras amplias y carriles seguros",
                    "En que es mejor eliminar todos los carriles bici",
                ),
                correct=1,
                explanation={
                    "ru": "Ключ — в сочетании надёжного общественного транспорта, широких тротуаров и безопасных велодорожек.",
                    "pl": "Kluczem jest łączenie sprawnego transportu publicznego, szerokich chodników i bezpiecznych ścieżek.",
                    "en": "The key is combining reliable public transit, wide sidewalks, and safe bike lanes.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-alquiler-compartido",
        level="B1",
        read_minutes=4,
        title_es="Compartir piso en otra ciudad",
        titles={
            "ru": "Совместная аренда в другом городе",
            "pl": "Wspólne mieszkanie w innym mieście",
            "en": "Sharing a flat in another city",
        },
        summaries={
            "ru": "Как договориться о бюджете, правилах и тишине с соседями по квартире.",
            "pl": "Jak ustalić budżet, zasady i ciszę nocną ze współlokatorami.",
            "en": "Agreeing on rent splits, house rules, and quiet hours with flatmates.",
        },
        paragraphs=(
            "Cuando Sofía se mudó a Valencia por un nuevo trabajo, decidió compartir piso durante el primer año para ahorrar dinero y conocer gente. Antes de elegir habitación, visitó cuatro apartamentos y preguntó siempre cuánto se pagaba de luz, agua e internet.",
            "Al principio le preocupaba que los horarios distintos provocaran discusiones, pero sus dos compañeros propusieron fijar normas sencillas desde el primer día: repartir la limpieza por semanas, avisar antes de invitar a varias personas y respetar el silencio a partir de las once.",
            "Seis meses después, Sofía asegura que la convivencia funciona mucho mejor de lo que esperaba. Aunque echa de menos tener la cocina solo para ella, agradece contar con un ambiente tranquilo y poder compartir gastos inesperados sin agobios.",
        ),
        glossary=(
            ("compartir piso", "снимать квартиру совместно", "wynajmować mieszkanie wspólnie", "to share a flat"),
            ("ahorrar dinero", "экономить деньги", "oszczędzać pieniądze", "to save money"),
            ("fijar normas", "установить правила", "ustalić zasady", "to set rules"),
            ("repartir la limpieza", "распределить уборку", "podzielić sprzątanie", "to split the cleaning"),
            ("la convivencia", "совместное проживание", "wspólne mieszkanie / współżycie", "living together"),
            ("echar de menos", "скучать по / не хватать", "tęsknić za", "to miss"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Почему София решила снимать квартиру с соседями в первый год?",
                    "pl": "Dlaczego Sofía zdecydowała się na wspólne mieszkanie przez pierwszy rok?",
                    "en": "Why did Sofía decide to share a flat during her first year?",
                },
                options=(
                    "Para ahorrar dinero y conocer gente",
                    "Porque su empresa prohibía vivir sola",
                    "Para estar más lejos de su nuevo trabajo",
                ),
                correct=0,
                explanation={
                    "ru": "В первом абзаце: «para ahorrar dinero y conocer gente» — чтобы сэкономить и познакомиться с людьми.",
                    "pl": "W pierwszym akapicie: «para ahorrar dinero y conocer gente» — żeby zaoszczędzić i poznać ludzi.",
                    "en": "In the first paragraph: to save money and meet people.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "О каком правиле договорились соседи с первого дня?",
                    "pl": "Jaką zasadę współlokatorzy ustalili od pierwszego dnia?",
                    "en": "What rule did the flatmates agree on from day one?",
                },
                options=(
                    "No cocinar nunca entre semana",
                    "Repartir la limpieza por semanas y respetar el silencio desde las once",
                    "Cambiar de habitación cada mes",
                ),
                correct=1,
                explanation={
                    "ru": "Во втором абзаце: распределить уборку по неделям, предупреждать о гостях и соблюдать тишину после 23:00.",
                    "pl": "W drugim akapicie: podział sprzątania tygodniowo, uprzedzanie o gościach i cisza od 23:00.",
                    "en": "In the second paragraph: rotating cleaning weekly, giving notice before guests, and quiet hours after 11 p.m.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Как София оценивает совместное проживание через полгода?",
                    "pl": "Jak Sofía ocenia wspólne mieszkanie po pół roku?",
                    "en": "How does Sofía feel about the arrangement six months later?",
                },
                options=(
                    "Funciona mucho mejor de lo que esperaba, aunque echa de menos tener la cocina sola",
                    "Quiere mudarse inmediatamente por las discusiones diarias",
                    "Lamenta no haber alquilado un apartamento más caro",
                ),
                correct=0,
                explanation={
                    "ru": "В третьем абзаце: всё складывается гораздо лучше ожидаемого, хотя иногда ей не хватает собственной кухни.",
                    "pl": "W trzecim akapicie: wszystko układa się dużo lepiej niż się spodziewała, choć czasem brakuje jej własnej kuchni.",
                    "en": "In the third paragraph: it works much better than expected, though she misses having the kitchen to herself.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-habitos-digitales",
        level="B1",
        read_minutes=4,
        title_es="Descansar de las pantallas",
        titles={
            "ru": "Отдых от экранов",
            "pl": "Odpoczynek od ekranów",
            "en": "Taking a break from screens",
        },
        summaries={
            "ru": "Почему уведомления мешают концентрации и какие простые привычки помогают вернуть внимание.",
            "pl": "Dlaczego powiadomienia rozpraszają uwagę i jakie proste nawyki pomagają odzyskać skupienie.",
            "en": "Why notifications drain focus and simple habits that help reclaim attention.",
        },
        paragraphs=(
            "Cada vez más personas reconocen que miran el teléfono móvil sin darse cuenta docenas de veces al día. Entre mensajes laborales, noticias y redes sociales, resulta difícil concentrarse en una sola tarea durante más de veinte minutos seguidos.",
            "Para recuperar la atención, muchos usuarios han probado medidas sencillas: desactivar las notificaciones que no son urgentes, dejar el móvil fuera del dormitorio por la noche y fijar dos momentos concretos del día para revisar el correo electrónico.",
            "Quienes mantienen estos hábitos durante varias semanas notan que duermen mejor y terminan el trabajo con menos cansancio mental. No se trata de abandonar la tecnología, sino de decidir cuándo la usamos en lugar de reaccionar a cada aviso.",
        ),
        glossary=(
            ("sin darse cuenta", "сам того не замечая", "nie zdając sobie sprawy", "without realizing it"),
            ("las notificaciones", "уведомления", "powiadomienia", "notifications"),
            ("desactivar", "отключить", "wyłączyć", "to turn off / disable"),
            ("el dormitorio", "спальня", "sypialnia", "bedroom"),
            ("el cansancio mental", "умственная усталость", "zmęczenie psychiczne", "mental fatigue"),
            ("en lugar de", "вместо того чтобы", "zamiast", "instead of"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Что мешает многим концентрироваться на одной задаче?",
                    "pl": "Co utrudnia wielu osobom skupienie się na jednym zadaniu?",
                    "en": "What makes it hard for many people to focus on one task?",
                },
                options=(
                    "La falta de conexión a internet en casa",
                    "Mirar el móvil constantemente entre mensajes, noticias y redes sociales",
                    "Trabajar siempre en papel sin ordenador",
                ),
                correct=1,
                explanation={
                    "ru": "В первом абзаце: постоянная проверка телефона, рабочие сообщения, новости и соцсети.",
                    "pl": "W pierwszym akapicie: ciągłe sprawdzanie telefonu, wiadomości z pracy, newsy i media społecznościowe.",
                    "en": "In the first paragraph: constantly checking the phone amid work messages, news, and social media.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Какую меру упоминают в тексте для возвращения внимания?",
                    "pl": "Jakie działanie wymieniono w tekście, aby odzyskać skupienie?",
                    "en": "Which measure is mentioned for regaining focus?",
                },
                options=(
                    "Comprar un teléfono más grande",
                    "Desactivar notificaciones no urgentes y dejar el móvil fuera del dormitorio",
                    "Revisar el correo cada cinco minutos",
                ),
                correct=1,
                explanation={
                    "ru": "Во втором абзаце: отключить несрочные уведомления, оставлять телефон вне спальни и проверять почту в два фиксированных времени.",
                    "pl": "W drugim akapicie: wyłączenie niepilnych powiadomień, zostawienie telefonu poza sypialnią i sprawdzanie poczty o stałych porach.",
                    "en": "In the second paragraph: turning off non-urgent notifications and keeping the phone out of the bedroom.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "В чём главная мысль последнего абзаца?",
                    "pl": "Jaka jest główna myśl ostatniego akapitu?",
                    "en": "What is the main point of the final paragraph?",
                },
                options=(
                    "Hay que abandonar la tecnología por completo",
                    "Se trata de decidir cuándo usar la tecnología en lugar de reaccionar a cada aviso",
                    "Los hábitos digitales solo funcionan durante vacaciones",
                ),
                correct=1,
                explanation={
                    "ru": "Речь не об отказе от технологий, а об осознанном выборе момента, когда ими пользоваться.",
                    "pl": "Nie chodzi o rezygnację z technologii, lecz o świadome decydowanie, kiedy z niej korzystamy.",
                    "en": "It is not about abandoning technology, but choosing when to use it instead of reacting to every alert.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-etica-algoritmos",
        level="B2",
        read_minutes=5,
        title_es="Algoritmos y decisiones cotidianas",
        titles={
            "ru": "Алгоритмы и повседневные решения",
            "pl": "Algorytmy a codzienne decyzje",
            "en": "Algorithms and everyday decisions",
        },
        summaries={
            "ru": "Почему автоматические рекомендации экономят время, но требуют прозрачности и человеческого контроля.",
            "pl": "Dlaczego automatyczne rekomendacje oszczędzają czas, ale wymagają przejrzystości i ludzkiej kontroli.",
            "en": "Why automated recommendations save time yet demand transparency and human oversight.",
        },
        paragraphs=(
            "Desde la música que escuchamos hasta la evaluación de una solicitud de crédito, los sistemas automatizados influyen cada vez más en decisiones cotidianas. Sus defensores destacan que permiten procesar grandes volúmenes de datos con rapidez y reducir errores administrativos repetitivos.",
            "Sin embargo, numerosos especialistas advierten de que ningún algoritmo es completamente neutral. Si los datos históricos con los que se entrena reflejan sesgos previos, el sistema puede reproducirlos a gran escala sin que los usuarios comprendan por qué han recibido una respuesta determinada.",
            "Por ello, el debate actual no gira en torno a rechazar la automatización, sino a exigir criterios claros de transparencia. Resulta imprescindible que existan auditorías independientes y que cualquier persona pueda solicitar una revisión humana cuando una decisión afecte a sus derechos.",
        ),
        glossary=(
            ("los sesgos previos", "прежние предубеждения / смещения", "wcześniejsze uprzedzenia", "prior biases"),
            ("reproducir a gran escala", "воспроизводить в большом масштабе", "powielać na dużą skalę", "reproduce at scale"),
            ("girar en torno a", "вращаться вокруг / касаться", "obracać się wokół", "revolve around"),
            ("exigir transparencia", "требовать прозрачности", "wymagać przejrzystości", "demand transparency"),
            ("auditorías independientes", "независимые аудиты", "niezależne audyty", "independent audits"),
            ("una revisión humana", "пересмотр человеком", "weryfikacja przez człowieka", "a human review"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Какое преимущество автоматизированных систем выделяют их сторонники?",
                    "pl": "Jaką zaletę systemów zautomatyzowanych podkreślają ich zwolennicy?",
                    "en": "What advantage of automated systems do supporters highlight?",
                },
                options=(
                    "Que eliminan la necesidad de cualquier dato histórico",
                    "Que procesan grandes volúmenes de datos con rapidez y reducen errores repetitivos",
                    "Que garantizan decisiones completamente neutrales siempre",
                ),
                correct=1,
                explanation={
                    "ru": "В первом абзаце: быстрая обработка больших объёмов данных и снижение повторяющихся административных ошибок.",
                    "pl": "W pierwszym akapicie: szybkie przetwarzanie dużych zbiorów danych i ograniczenie powtarzalnych błędów.",
                    "en": "In the first paragraph: processing large volumes of data quickly and reducing repetitive clerical errors.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "О каком риске предупреждают специалисты во втором абзаце?",
                    "pl": "Przed jakim ryzykiem ostrzegają specjaliści w drugim akapicie?",
                    "en": "What risk do specialists warn about in the second paragraph?",
                },
                options=(
                    "De que el algoritmo reproduzca sesgos previos de los datos históricos a gran escala",
                    "De que los sistemas sean demasiado lentos para recomendar música",
                    "De que los usuarios entiendan demasiado bien el código fuente",
                ),
                correct=0,
                explanation={
                    "ru": "Если исторические данные содержат смещения, алгоритм может воспроизводить их в большом масштабе.",
                    "pl": "Jeśli dane historyczne zawierają uprzedzenia, algorytm może je powielać na dużą skalę.",
                    "en": "If historical training data contains biases, the system can reproduce them at scale.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что автор считает необходимым в заключительном абзаце?",
                    "pl": "Co autor uznaje za niezbędne w ostatnim akapicie?",
                    "en": "What does the author consider essential in the final paragraph?",
                },
                options=(
                    "Prohibir toda automatización en bancos y empresas",
                    "Auditorías independientes y el derecho a solicitar una revisión humana",
                    "Ocultar los criterios de transparencia a los usuarios",
                ),
                correct=1,
                explanation={
                    "ru": "Необходимы независимые аудиты и возможность запросить пересмотр решения человеком.",
                    "pl": "Niezbędne są niezależne audyty oraz prawo do poproszenia o weryfikację przez człowieka.",
                    "en": "Independent audits and the right to request human review when rights are affected.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-vivienda-urbana",
        level="B2",
        read_minutes=5,
        title_es="El reto del acceso a la vivienda",
        titles={
            "ru": "Проблема доступности жилья в городах",
            "pl": "Wyzwanie dostępności mieszkań w miastach",
            "en": "The challenge of urban housing affordability",
        },
        summaries={
            "ru": "Как рост арендных ставок меняет городские районы и какие меры обсуждают муниципалитеты.",
            "pl": "Jak rosnące czynsze zmieniają dzielnice miast i jakie rozwiązania rozważają samorządy.",
            "en": "How rising rents reshape neighborhoods and what policy levers cities debate.",
        },
        paragraphs=(
            "En varias capitales europeas, el precio del alquiler ha crecido en la última década mucho más deprisa que los salarios medios. Como consecuencia, numerosos jóvenes profesionales y familias se ven obligados a trasladarse a municipios periféricos, lo que alarga sus desplazamientos diarios.",
            "Los economistas señalan que el fenómeno responde a varios factores simultáneos: la escasez de vivienda pública, la conversión de pisos residenciales en alojamientos turísticos y la concentración del empleo cualificado en pocos núcleos urbanos.",
            "Aunque no existe una receta única, muchos urbanistas coinciden en que las soluciones duraderas requieren combinar medidas a corto y largo plazo: ampliar el parque de alquiler asequible, regular el uso turístico en barrios saturados y reforzar el transporte metropolitano.",
        ),
        glossary=(
            ("los salarios medios", "средние зарплаты", "średnie wynagrodzenia", "average wages"),
            ("verse obligado a", "быть вынужденным", "być zmuszonym do", "to be forced to"),
            ("la escasez", "нехватка / дефицит", "niedobór / brak", "shortage / scarcity"),
            ("alojamientos turísticos", "туристическое жильё", "zakwaterowanie turystyczne", "tourist rentals"),
            ("una receta única", "универсальный рецепт", "jedna uniwersalna recepta", "a single silver bullet"),
            ("el alquiler asequible", "доступная аренда", "przystępny najem", "affordable rental housing"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "К какому последствию приводит опережающий рост цен на аренду?",
                    "pl": "Do jakiej konsekwencji prowadzi szybszy wzrost czynszów niż płac?",
                    "en": "What consequence follows from rents rising faster than wages?",
                },
                options=(
                    "A que muchas personas se trasladen a la periferia y tengan desplazamientos más largos",
                    "A que desaparezca el transporte público en el centro",
                    "A que bajen los salarios en los municipios periféricos",
                ),
                correct=0,
                explanation={
                    "ru": "В первом абзаце: многие вынуждены переезжать на окраины, что удлиняет ежедневные поездки.",
                    "pl": "W pierwszym akapicie: wiele osób przeprowadza się na przedmieścia, co wydłuża codzienne dojazdy.",
                    "en": "In the first paragraph: many move to outer municipalities, lengthening daily commutes.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Какие причины проблемы называют экономисты?",
                    "pl": "Jakie przyczyny problemu wskazują ekonomiści?",
                    "en": "What causes of the shortage do economists point to?",
                },
                options=(
                    "Solo el aumento del teletrabajo en zonas rurales",
                    "La escasez de vivienda pública, pisos turísticos y concentración del empleo urbano",
                    "El exceso de vivienda pública vacía en el centro",
                ),
                correct=1,
                explanation={
                    "ru": "Во втором абзаце перечислены три фактора: нехватка муниципального жилья, туристическая аренда и концентрация рабочих мест.",
                    "pl": "W drugim akapicie wymieniono trzy czynniki: brak mieszkań komunalnych, najem turystyczny i koncentrację pracy.",
                    "en": "The second paragraph cites three factors: scarce public housing, tourist conversions, and concentrated urban jobs.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "В чём сходятся урбанисты в третьем абзаце?",
                    "pl": "W czym zgadzają się urbaniści w trzecim akapicie?",
                    "en": "What do urban planners agree on in the third paragraph?",
                },
                options=(
                    "En que existe una receta única e inmediata",
                    "En combinar alquiler asequible, regulación turística y mejor transporte metropolitano",
                    "En eliminar los barrios periféricos por completo",
                ),
                correct=1,
                explanation={
                    "ru": "Устойчивое решение требует сочетания доступного арендного фонда, регулирования туристической аренды и развития пригородного транспорта.",
                    "pl": "Trwałe rozwiązanie wymaga łączenia przystępnego najmu, regulacji najmu turystycznego i lepszego transportu.",
                    "en": "Lasting solutions combine affordable rentals, regulating tourist units in saturated districts, and stronger metro transit.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-trabajo-intergeneracional",
        level="B2",
        read_minutes=5,
        title_es="Equipos de varias generaciones",
        titles={
            "ru": "Команды разных поколений",
            "pl": "Zespoły wielopokoleniowe",
            "en": "Multigenerational teams",
        },
        summaries={
            "ru": "Как сочетать опыт старших специалистов и цифровые привычки молодёжи без стереотипов.",
            "pl": "Jak łączyć doświadczenie starszych specjalistów i cyfrowe nawyki młodszych bez stereotypów.",
            "en": "Blending senior experience with younger digital habits without falling into stereotypes.",
        },
        paragraphs=(
            "En muchas empresas conviven hoy profesionales de cuatro generaciones distintas, con expectativas muy diversas sobre el horario, la comunicación y el liderazgo. Mientras algunos valoran las reuniones presenciales y las decisiones jerárquicas, otros prefieren mensajes breves y autonomía en la gestión del tiempo.",
            "Los estudios de organización laboral muestran que los roces rara vez se deben a la edad en sí, sino a normas implícitas que nadie ha explicado. Cuando se acuerdan canales claros para asuntos urgentes y se promueve la mentoría inversa, la diversidad de edades mejora la calidad de las decisiones.",
            "En última instancia, un equipo eficaz no intenta que todos trabajen de idéntica manera, sino que aprovecha la memoria institucional de los veteranos junto con la agilidad tecnológica de quienes acaban de incorporarse.",
        ),
        glossary=(
            ("convivir", "сосуществовать / работать бок о бок", "współistnieć", "to coexist"),
            ("los roces", "трения / мелкие конфликты", "tarcia / drobne spięcia", "friction"),
            ("normas implícitas", "негласные правила", "niepisane zasady", "unspoken rules"),
            ("la mentoría inversa", "обратное наставничество", "mentoring odwrócony", "reverse mentoring"),
            ("en última instancia", "в конечном счёте", "ostatecznie", "ultimately"),
            ("la memoria institucional", "институциональная память", "pamięć instytucjonalna", "institutional memory"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "В чём, по мнению исследователей, чаще всего кроется причина трений в разновозрастных командах?",
                    "pl": "Gdzie według badaczy najczęściej leży przyczyna tarć w zespołach różnowiekowych?",
                    "en": "According to workplace studies, what most often causes friction in multigenerational teams?",
                },
                options=(
                    "En normas implícitas que nadie ha explicado, más que en la edad en sí",
                    "Únicamente en la diferencia de salarios entre departamentos",
                    "En que los veteranos rechazan cualquier tipo de comunicación",
                ),
                correct=0,
                explanation={
                    "ru": "Во втором абзаце: трения редко связаны с самим возрастом — чаще с негласными правилами, которые никто не проговорил.",
                    "pl": "W drugim akapicie: tarcia rzadko wynikają z samego wieku, częściej z niepisanych zasad.",
                    "en": "In the second paragraph: friction rarely stems from age itself, but from unspoken rules nobody explained.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Какая практика помогает улучшить качество решений в таких командах?",
                    "pl": "Jaka praktyka pomaga poprawić jakość decyzji w takich zespołach?",
                    "en": "Which practice helps improve decision quality in these teams?",
                },
                options=(
                    "Prohibir el uso de mensajes breves en horario laboral",
                    "Acordar canales claros para urgencias y promover la mentoría inversa",
                    "Separar a los empleados en oficinas según su año de nacimiento",
                ),
                correct=1,
                explanation={
                    "ru": "Чёткие каналы для срочных вопросов и обратное наставничество повышают качество решений.",
                    "pl": "Jasne kanały dla spraw pilnych i mentoring odwrócony poprawiają jakość decyzji.",
                    "en": "Agreeing on clear urgent channels and promoting reverse mentoring improves decisions.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что характеризует эффективную команду в последнем абзаце?",
                    "pl": "Co charakteryzuje skuteczny zespół w ostatnim akapicie?",
                    "en": "What characterizes an effective team in the final paragraph?",
                },
                options=(
                    "Obligar a todos a trabajar de idéntica manera",
                    "Combinar la memoria institucional de los veteranos con la agilidad tecnológica de los nuevos",
                    "Reemplazar toda la experiencia previa por herramientas nuevas",
                ),
                correct=1,
                explanation={
                    "ru": "Эффективная команда сочетает институциональную память опытных коллег с технологической гибкостью новичков.",
                    "pl": "Skuteczny zespół łączy pamięć instytucjonalną weteranów ze sprawnością technologiczną nowych osób.",
                    "en": "It blends veterans' institutional memory with newcomers' technological agility.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-energia-renovable",
        level="B2",
        read_minutes=5,
        title_es="Transición energética en los barrios",
        titles={
            "ru": "Энергопереход в городских районах",
            "pl": "Transformacja energetyczna w dzielnicach",
            "en": "Neighborhood energy transition",
        },
        summaries={
            "ru": "Как локальные энергетические сообщества снижают счета за свет и какие барьеры им мешают.",
            "pl": "Jak lokalne wspólnoty energetyczne obniżają rachunki za prąd i jakie bariery napotykają.",
            "en": "How local energy communities cut electricity bills and what hurdles still slow them down.",
        },
        paragraphs=(
            "En varios barrios españoles están surgiendo comunidades energéticas locales que instalan paneles solares compartidos en tejados de colegios, mercados o bloques de viviendas. Gracias a este modelo, los vecinos pueden consumir electricidad limpia producida a pocos metros de su casa y reducir la factura mensual.",
            "No obstante, poner en marcha una iniciativa de este tipo exige superar obstáculos administrativos y financieros. Muchas asociaciones vecinales señalan que los permisos de conexión a la red tardan meses y que la inversión inicial resulta difícil de asumir sin subvenciones públicas.",
            "A pesar de estas trabas, los expertos en energía sostienen que el autoconsumo compartido desempeñará un papel decisivo en la próxima década, siempre que se simplifiquen los trámites y se garantice el acceso a familias con menos recursos.",
        ),
        glossary=(
            ("comunidades energéticas", "энергетические сообщества", "wspólnoty energetyczne", "energy communities"),
            ("la factura mensual", "ежемесячный счёт (за свет)", "miesięczny rachunek", "monthly bill"),
            ("obstáculos administrativos", "административные барьеры", "bariery administracyjne", "administrative hurdles"),
            ("asumir la inversión", "взять на себя инвестицию", "udźwignąć inwestycję", "shoulder the investment"),
            ("las trabas", "препятствия / препоны", "przeszkody / utrudnienia", "obstacles / red tape"),
            ("el autoconsumo compartido", "совместное самопотребление энергии", "wspólna autokonsumpcja", "shared self-consumption"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Где локальные энергетические сообщества устанавливают общие солнечные панели?",
                    "pl": "Gdzie lokalne wspólnoty energetyczne instalują wspólne panele słoneczne?",
                    "en": "Where do local energy communities install shared solar panels?",
                },
                options=(
                    "En tejados de colegios, mercados o bloques de viviendas",
                    "Únicamente en parques naturales protegidos",
                    "Solo en fábricas situadas fuera del país",
                ),
                correct=0,
                explanation={
                    "ru": "В первом абзаце: на крышах школ, рынков и жилых домов.",
                    "pl": "W pierwszym akapicie: na dachach szkół, targowisk i bloków mieszkalnych.",
                    "en": "In the first paragraph: on roofs of schools, markets, or apartment blocks.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Какие препятствия упоминают соседские ассоциации?",
                    "pl": "Jakie przeszkody wymieniają stowarzyszenia mieszkańców?",
                    "en": "What obstacles do neighborhood associations point out?",
                },
                options=(
                    "Que no hay suficiente sol en verano",
                    "Que los permisos de conexión tardan meses y la inversión inicial cuesta sin subvenciones",
                    "Que los vecinos no quieren reducir su factura mensual",
                ),
                correct=1,
                explanation={
                    "ru": "Разрешения на подключение к сети занимают месяцы, а стартовые инвестиции трудно потянуть без субсидий.",
                    "pl": "Pozwolenia na przyłączenie trwają miesiące, a inwestycja początkowa jest trudna bez dotacji.",
                    "en": "Grid-connection permits take months and upfront costs are hard to shoulder without subsidies.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "При каком условии совместное самопотребление сыграет решающую роль?",
                    "pl": "Pod jakim warunkiem wspólna autokonsumpcja odegra kluczową rolę?",
                    "en": "Under what condition will shared self-consumption play a decisive role?",
                },
                options=(
                    "Siempre que se simplifiquen los trámites y se garantice el acceso a familias con menos recursos",
                    "Si se eliminan todas las subvenciones públicas",
                    "Solo si se prohíben los paneles en los colegios",
                ),
                correct=0,
                explanation={
                    "ru": "При условии упрощения процедур и обеспечения доступа для семей с невысоким доходом.",
                    "pl": "Pod warunkiem uproszczenia procedur i zapewnienia dostępu rodzinom o niższych dochodach.",
                    "en": "Provided red tape is simplified and lower-income families have guaranteed access.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-hipoteca-clara",
        level="B1",
        read_minutes=4,
        title_es="Leer la letra pequeña antes de firmar",
        titles={
            "ru": "Мелкий шрифт перед подписанием договора",
            "pl": "Drobny druk przed podpisaniem umowy",
            "en": "Reading the fine print before signing",
        },
        summaries={
            "ru": "Почему стоит сравнить предложения разных банков и проверить комиссии до сделки.",
            "pl": "Dlaczego warto porównać oferty kilku banków i sprawdzić prowizje przed podpisaniem.",
            "en": "Why comparing bank offers and checking fees before signing pays off.",
        },
        paragraphs=(
            "Cuando Sofía y Daniel decidieron comprar su primer piso en Valencia, pensaron que lo más difícil sería encontrar la vivienda adecuada. Sin embargo, al pedir la hipoteca descubrieron que cada banco aplicaba comisiones y seguros distintos.",
            "Antes de que firmaran ningún documento, una asesora independiente les recomendó solicitar la ficha informativa en tres entidades diferentes. Así pudieron comprobar qué coste tenía la apertura del préstamo y si había penalización por amortizar antes de tiempo.",
            "Gracias a esa comparación, eligieron una oferta con condiciones claras y sin productos vinculados innecesarios. Hoy recomiendan a sus amigos leer cada cláusula con calma y preguntar todo lo que no quede claro.",
        ),
        glossary=(
            ("la letra pequeña", "мелкий шрифт (скрытые условия)", "drobny druk", "the fine print"),
            ("la hipoteca", "ипотека", "kredyt hipoteczny", "mortgage"),
            ("la comisión de apertura", "комиссия за оформление", "prowizja za uruchomienie", "origination fee"),
            ("amortizar antes de tiempo", "погасить досрочно", "spłacić przed terminem", "pay off early"),
            ("productos vinculados", "навязанные доп. услуги", "produkty powiązane", "tied products"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Что удивило Софию и Даниэля при оформлении ипотеки?",
                    "pl": "Co zaskoczyło Sofię i Daniela przy wniosku o kredyt?",
                    "en": "What surprised Sofía and Daniel when applying for a mortgage?",
                },
                options=(
                    "Que cada banco aplicaba comisiones y seguros distintos",
                    "Que todos los bancos ofrecían exactamente el mismo contrato",
                    "Que no hacía falta firmar ningún documento",
                ),
                correct=0,
                explanation={
                    "ru": "Каждый банк применял разные комиссии и страховки.",
                    "pl": "Każdy bank stosował inne prowizje i ubezpieczenia.",
                    "en": "Each bank applied different fees and insurance requirements.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Что порекомендовала им независимая консультантка?",
                    "pl": "Co zaleciła im niezależna doradczyni?",
                    "en": "What did the independent advisor recommend?",
                },
                options=(
                    "Firmar en el primer banco sin comparar",
                    "Solicitar la ficha informativa en tres entidades diferentes",
                    "Esperar cinco años antes de buscar piso",
                ),
                correct=1,
                explanation={
                    "ru": "Запросить информационный лист в трёх разных банках до подписания.",
                    "pl": "Poprosić o kartę informacyjną w trzech różnych bankach.",
                    "en": "Requesting the information sheet from three different banks.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Какой итог они вынесли из своего опыта?",
                    "pl": "Jaki wniosek wyciągnęli ze swojego doświadczenia?",
                    "en": "What takeaway do they share from their experience?",
                },
                options=(
                    "Leer cada cláusula con calma y preguntar lo que no quede claro",
                    "Evitar hablar con el personal del banco",
                    "Aceptar siempre todos los seguros adicionales",
                ),
                correct=0,
                explanation={
                    "ru": "Спокойно читать каждый пункт и спрашивать всё, что остаётся неясным.",
                    "pl": "Spokojnie czytać każdy zapis i pytać o wszystko, co niejasne.",
                    "en": "Reading every clause calmly and asking about anything unclear.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-voluntariado-barrio",
        level="B1",
        read_minutes=4,
        title_es="Aprender y ayudar en el centro cívico",
        titles={
            "ru": "Учиться и помогать в общественном центре",
            "pl": "Uczyć się i pomagać w domu kultury",
            "en": "Learning and helping at the community centre",
        },
        summaries={
            "ru": "Как соседские мастер-классы помогают новичкам практиковать язык и находить друзей.",
            "pl": "Jak sąsiedzkie warsztaty pomagają ćwiczyć język i poznawać nowych ludzi.",
            "en": "How neighbourhood workshops help newcomers practise Spanish and build connections.",
        },
        paragraphs=(
            "Hace seis meses, varios vecinos de Bilbao empezaron a organizar intercambios de idiomas y talleres de informática en el centro cívico del barrio. La idea nació porque muchas personas mayores necesitaban ayuda con los trámites digitales y los recién llegados querían practicar español.",
            "Hoy el grupo lleva más de veinte encuentros celebrados y sigue ampliando su horario cada trimestre. Mientras unos enseñan a usar aplicaciones bancarias o pedir cita médica por internet, otros comparten recetas, libros y consejos sobre la ciudad.",
            "Quienes participan destacan que el ambiente relajado quita el miedo a equivocarse. Para muchos, una hora a la semana en la mesa del centro cívico vale tanto como varias clases teóricas.",
        ),
        glossary=(
            ("el centro cívico", "общественный центр", "dom kultury / centrum lokalne", "community centre"),
            ("los trámites digitales", "цифровые / онлайн-процедуры", "sprawy cyfrowe", "digital paperwork"),
            ("los recién llegados", "недавно приехавшие", "nowo przybyli", "newcomers"),
            ("seguir ampliando", "продолжать расширять", "nadal rozszerzać", "keep expanding"),
            ("quitar el miedo", "снять страх", "przełamać strach", "take away the fear"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Почему возникла идея мастер-классов в общественном центре?",
                    "pl": "Skąd wziął się pomysł warsztatów w domu kultury?",
                    "en": "Why did the idea for the community workshops start?",
                },
                options=(
                    "Porque personas mayores necesitaban ayuda digital y los recién llegados querían practicar español",
                    "Porque cerraron todas las bibliotecas de Bilbao",
                    "Para vender cursos caros de informática",
                ),
                correct=0,
                explanation={
                    "ru": "Пожилым людям нужна была помощь с онлайн-услугами, а приезжим — практика испанского.",
                    "pl": "Seniorzy potrzebowali wsparcia cyfrowego, a przyjezdni praktyki hiszpańskiego.",
                    "en": "Older residents needed digital help while newcomers wanted Spanish practice.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Как развивается проект сейчас?",
                    "pl": "Jak projekt rozwija się obecnie?",
                    "en": "How is the project developing now?",
                },
                options=(
                    "Ha terminado tras dos reuniones",
                    "Lleva más de veinte encuentros y sigue ampliando su horario cada trimestre",
                    "Solo acepta inscripciones una vez al año",
                ),
                correct=1,
                explanation={
                    "ru": "Прошло уже более двадцати встреч, и расписание продолжают расширять каждый квартал.",
                    "pl": "Odbyło się ponad dwadzieścia spotkań, a grafik nadal się rozszerza co kwartał.",
                    "en": "It has held over twenty meetups and keeps expanding its schedule every term.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что особенно ценят участники этих встреч?",
                    "pl": "Co szczególnie cenią uczestnicy spotkań?",
                    "en": "What do participants value most about these meetups?",
                },
                options=(
                    "El ambiente relajado que quita el miedo a equivocarse",
                    "Los exámenes escritos obligatorios cada viernes",
                    "La obligación de hablar solo por teléfono",
                ),
                correct=0,
                explanation={
                    "ru": "Спокойную атмосферу, которая снимает страх ошибиться.",
                    "pl": "Swobodną atmosferę, która zdejmuje lęk przed błędem.",
                    "en": "The relaxed atmosphere that removes the fear of making mistakes.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-movilidad-urbana",
        level="B2",
        read_minutes=5,
        title_es="Calles peatonales y transporte nocturno",
        titles={
            "ru": "Пешеходные улицы и ночной транспорт",
            "pl": "Ulice piesze i komunikacja nocna",
            "en": "Pedestrian streets and night transit",
        },
        summaries={
            "ru": "Аргументы жителей, магазинов и муниципалитета в споре о центре без автомобилей.",
            "pl": "Argumenty mieszkańców, sklepów i miasta w debacie o centrum bez samochodów.",
            "en": "Arguments from residents, shops, and city hall in the car-free centre debate.",
        },
        paragraphs=(
            "Cuando el ayuntamiento propuso cerrar al tráfico privado seis calles del casco antiguo, el debate se encendió en cuestión de días. Algunos comerciantes temían perder clientes que llegaban en coche desde las afueras, mientras otros vecinos celebraban la reducción del ruido.",
            "Para buscar un consenso, la concejalía publicó datos de ciudades similares y abrió una consulta pública. Los informes mostraban que, tras ampliar las aceras, las ventas en comercios de proximidad crecían siempre que se mantuviera un transporte público frecuente.",
            "Finalmente se aprobó una fase piloto de seis meses con tal de que se reforzaran los autobuses nocturnos y las zonas de carga y descarga por la mañana.",
        ),
        glossary=(
            ("el casco antiguo", "исторический центр", "stare miasto", "historic centre"),
            ("encenderse el debate", "вспыхнуть (о споре)", "rozgorzeć (o debacie)", "spark a heated debate"),
            ("comercios de proximidad", "локальные магазины у дома", "lokalne sklepy", "neighbourhood shops"),
            ("la consulta pública", "общественные консультации", "konsultacje społeczne", "public consultation"),
            ("con tal de que", "при условии что", "pod warunkiem że", "provided that"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Чего опасались некоторые владельцы магазинов в начале спора?",
                    "pl": "Czego obawiali się niektórzy właściciele sklepów na początku sporu?",
                    "en": "What did some shopkeepers fear at the start of the debate?",
                },
                options=(
                    "Perder clientes que llegaban en coche desde las afueras",
                    "Que hubiera demasiados autobuses nocturnos",
                    "Que las calles fueran demasiado silenciosas para dormir",
                ),
                correct=0,
                explanation={
                    "ru": "Потерять покупателей, приезжавших на машине из пригородов.",
                    "pl": "Utraty klientów przyjeżdżających samochodem z przedmieść.",
                    "en": "Losing customers who drove in from the suburbs.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "При каком условии росли продажи в локальных магазинах по данным отчётов?",
                    "pl": "Pod jakim warunkiem rosła sprzedaż w lokalnych sklepach według raportów?",
                    "en": "Under what condition did local shop sales grow according to reports?",
                },
                options=(
                    "Si se cerraba también el metro los fines de semana",
                    "Siempre que se mantuviera un transporte público frecuente",
                    "Únicamente en invierno cuando llueve poco",
                ),
                correct=1,
                explanation={
                    "ru": "При условии сохранения частого общественного транспорта.",
                    "pl": "Pod warunkiem utrzymania częstego transportu publicznego.",
                    "en": "Provided frequent public transit was maintained.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Как был запущен шестимесячный пилотный этап?",
                    "pl": "Na jakich warunkach uruchomiono sześciomiesięczny pilotaż?",
                    "en": "On what condition was the six-month pilot approved?",
                },
                options=(
                    "Con tal de que se reforzaran los autobuses nocturnos y las zonas de carga matinales",
                    "Eliminando todas las zonas de carga y descarga",
                    "Prohibiendo caminar por las aceras por la noche",
                ),
                correct=0,
                explanation={
                    "ru": "При условии усиления ночных автобусов и утренних зон разгрузки.",
                    "pl": "Pod warunkiem wzmocnienia autobusów nocnych i porannych stref dostaw.",
                    "en": "Provided night buses and morning loading zones were reinforced.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-derechos-consumo",
        level="B2",
        read_minutes=5,
        title_es="Garantías, vales y reclamaciones",
        titles={
            "ru": "Гарантии, ваучеры и претензии",
            "pl": "Gwarancje, bony i reklamacje",
            "en": "Warranties, vouchers, and claims",
        },
        summaries={
            "ru": "Когда покупатель имеет право на полный возврат денег и как правильно оформить жалобу.",
            "pl": "Kiedy kupujący ma prawo do pełnego zwrotu pieniędzy i jak złożyć reklamację.",
            "en": "When buyers are entitled to a full refund and how to escalate a claim properly.",
        },
        paragraphs=(
            "Muchas personas creen que, si un electrodoméstico falla a los pocos meses de comprarlo, la tienda puede limitarse a entregar un vale de compra. Sin embargo, la normativa de consumo distingue entre un cambio voluntario por gusto y una falta de conformidad del producto.",
            "Por mucho que un comercio alegue sus políticas internas, la garantía legal obliga a reparar o sustituir el artículo sin coste alguno para el cliente. Si la reparación no es posible o se retrasa de forma injustificada, el comprador puede exigir una rebaja o el reembolso íntegro.",
            "Para respaldar la solicitud conviene conservar el justificante de pago y presentar la reclamación por escrito. En caso de no recibir respuesta en el plazo establecido, las oficinas municipales de consumo tramitan la mediación gratuita.",
        ),
        glossary=(
            ("el vale de compra", "магазинный ваучер", "bon zakupowy", "store voucher"),
            ("la falta de conformidad", "несоответствие товара условиям / брак", "niezgodność towaru z umową", "lack of conformity / defect"),
            ("por mucho que", "сколько бы ни", "choćby nie wiem jak", "no matter how much"),
            ("el reembolso íntegro", "полный возврат средств", "pełny zwrot środków", "full refund"),
            ("el justificante de pago", "подтверждение оплаты / чек", "dowód zakupu", "proof of payment"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Что различают нормы защиты прав потребителей?",
                    "pl": "Co rozróżniają przepisy o ochronie konsumenta?",
                    "en": "What does consumer law distinguish between?",
                },
                options=(
                    "Un cambio voluntario por gusto y una falta de conformidad del producto",
                    "Compras hechas en lunes y compras hechas en sábado",
                    "Productos de madera y productos de metal",
                ),
                correct=0,
                explanation={
                    "ru": "Добровольный обмен по вкусу и несоответствие (брак) товара.",
                    "pl": "Dobrowolną wymianę z wyboru i niezgodność towaru z umową.",
                    "en": "A voluntary preference exchange versus a product defect / lack of conformity.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Когда покупатель может требовать скидку или полный возврат денег?",
                    "pl": "Kiedy kupujący może żądać obniżki ceny lub pełnego zwrotu?",
                    "en": "When can the buyer demand a price reduction or full refund?",
                },
                options=(
                    "Solo si pierde el justificante de pago",
                    "Si la reparación no es posible o se retrasa de forma injustificada",
                    "Únicamente antes de abrir la caja en la tienda",
                ),
                correct=1,
                explanation={
                    "ru": "Если ремонт невозможен или необоснованно затягивается.",
                    "pl": "Jeśli naprawa nie jest możliwa lub nadmiernie się opóźnia.",
                    "en": "When repair is impossible or unreasonably delayed.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что рекомендуется сделать для подтверждения претензии?",
                    "pl": "Co warto zrobić, aby udokumentować reklamację?",
                    "en": "What is recommended to back up a formal claim?",
                },
                options=(
                    "Conservar el justificante de pago y presentar la reclamación por escrito",
                    "Tirar la factura y discutir solo de palabra",
                    "Esperar dos años antes de avisar a la tienda",
                ),
                correct=0,
                explanation={
                    "ru": "Сохранить чек/подтверждение оплаты и подать претензию в письменном виде.",
                    "pl": "Zachować dowód zakupu i złożyć reklamację na piśmie.",
                    "en": "Keep proof of payment and submit the complaint in writing.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-consulta-especialista",
        level="B1",
        read_minutes=4,
        title_es="Seguir las pautas después de la consulta",
        titles={
            "ru": "Выполнять рекомендации после приёма",
            "pl": "Przestrzeganie zaleceń po wizycie",
            "en": "Following medical advice after a visit",
        },
        summaries={
            "ru": "Как пациенты фиксируют назначения врача и планируют контрольный визит.",
            "pl": "Jak pacjenci zapisują zalecenia lekarza i planują wizytę kontrolną.",
            "en": "How patients keep track of specialist instructions and schedule follow-ups.",
        },
        paragraphs=(
            "Cuando salimos de la consulta de un especialista, es fácil olvidar algún detalle sobre las dosis o los ejercicios recomendados. Por eso, Laura siempre pide que le anoten las pautas por escrito antes de marcharse.",
            "La semana pasada el traumatólogo le recomendó que descansara unos días y evitara cargar peso. Además, le indicó que pidiera cita de revisión en quince días si las molestias no disminuían.",
            "Anotar cada indicación en el teléfono le ayudó a cumplir la fisioterapia sin dudas y a llegar preparada a la segunda visita.",
        ),
        glossary=(
            ("las pautas", "рекомендации / предписания", "zalecenia", "guidelines / instructions"),
            ("cargar peso", "поднимать тяжести", "dźwigać ciężary", "lift heavy weights"),
            ("la cita de revisión", "повторный приём", "wizyta kontrolna", "follow-up appointment"),
            ("disminuir", "уменьшаться / стихать", "zmniejszać się", "subside / decrease"),
            ("cumplir con", "соблюдать / выполнять", "przestrzegać", "follow through with"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Что Лаура всегда просит сделать перед уходом от специалиста?",
                    "pl": "O co Laura zawsze prosi przed wyjściem od specjalisty?",
                    "en": "What does Laura always ask for before leaving a specialist?",
                },
                options=(
                    "Que le anoten las pautas por escrito",
                    "Que le cambien la receta por otra más cara",
                    "Que no le den ninguna cita de revisión",
                ),
                correct=0,
                explanation={
                    "ru": "Она просит записать рекомендации письменно.",
                    "pl": "Prosi o zapisanie zaleceń na piśmie.",
                    "en": "She asks for the guidelines in writing.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Что порекомендовал ей травматолог на прошлой неделе?",
                    "pl": "Co zalecił jej ortopeda w zeszłym tygodniu?",
                    "en": "What did the specialist recommend last week?",
                },
                options=(
                    "Correr todos los días sin descanso",
                    "Descansar unos días y evitar cargar peso",
                    "Suspender la fisioterapia de inmediato",
                ),
                correct=1,
                explanation={
                    "ru": "Отдохнуть несколько дней и избегать поднятия тяжестей.",
                    "pl": "Odpocząć kilka dni i unikać dźwigania.",
                    "en": "Rest for a few days and avoid lifting heavy weights.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Чем ей помогли заметки в телефоне?",
                    "pl": "W czym pomogły jej notatki w telefonie?",
                    "en": "How did notes on her phone help her?",
                },
                options=(
                    "A cumplir la fisioterapia sin dudas y llegar preparada a la segunda visita",
                    "A olvidar la hora de la consulta",
                    "A evitar pedir cita de revisión",
                ),
                correct=0,
                explanation={
                    "ru": "Выполнять физиотерапию без сомнений и подготовиться ко второму визиту.",
                    "pl": "Wykonywać fizjoterapię bez wątpliwości i przygotować się do drugiej wizyty.",
                    "en": "Complete physiotherapy smoothly and arrive prepared for the second visit.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b1-coche-alquiler",
        level="B1",
        read_minutes=4,
        title_es="Revisar el coche y la póliza antes de salir",
        titles={
            "ru": "Осмотр авто и страховки перед поездкой",
            "pl": "Sprawdzenie auta i polisy przed wyjazdem",
            "en": "Checking the rental car and policy before driving",
        },
        summaries={
            "ru": "На что обратить внимание при получении арендованного автомобиля и выборе франшизы.",
            "pl": "Na co zwrócić uwagę przy odbiorze wynajętego auta i wyborze udziału własnego.",
            "en": "What to inspect when picking up a rental car and choosing excess coverage.",
        },
        paragraphs=(
            "Al recoger un coche de alquiler en el aeropuerto, muchos viajeros tienen prisa y firman sin mirar la carrocería. Sin embargo, dedicar cinco minutos a hacer fotos evita malentendidos al devolver el vehículo.",
            "También conviene preguntar qué cubriría el seguro si hubiera un pequeño golpe o un pinchazo en la carretera. A veces la franquicia básica es alta y compensa comparar el coste de ampliarla.",
            "Si además se guarda el teléfono de asistencia en ruta antes de arrancar, cualquier imprevisto durante el viaje se resuelve con mucha más calma.",
        ),
        glossary=(
            ("la carrocería", "кузов автомобиля", "karoseria", "car bodywork"),
            ("el pinchazo", "прокол колеса", "przebicie opony", "flat tyre / puncture"),
            ("la franquicia", "франшиза (по страховке)", "udział własny", "insurance excess / deductible"),
            ("ampliar el seguro", "расширить страховку", "rozszerzyć ubezpieczenie", "extend insurance"),
            ("la asistencia en ruta", "помощь на дороге", "pomoc drogowa", "roadside assistance"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Зачем тратить пять минут на фото автомобиля при получении?",
                    "pl": "Po co poświęcić pięć minut na zdjęcia auta przy odbiorze?",
                    "en": "Why spend five minutes taking photos when picking up the car?",
                },
                options=(
                    "Para evitar malentendidos al devolver el vehículo",
                    "Para pagar más por la gasolina",
                    "Para no tener que firmar el contrato",
                ),
                correct=0,
                explanation={
                    "ru": "Чтобы избежать недоразумений при возврате машины.",
                    "pl": "Aby uniknąć nieporozumień przy zwrocie samochodu.",
                    "en": "To avoid misunderstandings when returning the vehicle.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Что стоит уточнить про страховку перед выездом?",
                    "pl": "O co warto zapytać w sprawie ubezpieczenia przed wyjazdem?",
                    "en": "What is worth checking about insurance before setting off?",
                },
                options=(
                    "Qué cubriría el seguro si hubiera un pequeño golpe o un pinchazo",
                    "Si el coche tiene radio de color rojo",
                    "Cuántos semáforos hay en la ciudad",
                ),
                correct=0,
                explanation={
                    "ru": "Что покроет страховка при небольшом ударе или проколе колеса.",
                    "pl": "Co pokryłoby ubezpieczenie w razie stłuczki lub przebicia opony.",
                    "en": "What the policy would cover in case of a minor bump or puncture.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что помогает спокойнее решить неожиданность в дороге?",
                    "pl": "Co pomaga spokojniej rozwiązać niespodziankę na trasie?",
                    "en": "What helps handle a road surprise more calmly?",
                },
                options=(
                    "Guardar el teléfono de asistencia en ruta antes de arrancar",
                    "Dejar el contrato en el hotel",
                    "Apagar el teléfono durante todo el viaje",
                ),
                correct=0,
                explanation={
                    "ru": "Сохранить номер помощи на дороге ещё до начала поездки.",
                    "pl": "Zapisać numer pomocy drogowej przed ruszeniem w trasę.",
                    "en": "Saving the roadside assistance number before starting the trip.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-etica-datos",
        level="B2",
        read_minutes=5,
        title_es="Auditar algoritmos antes de usarlos",
        titles={
            "ru": "Аудит алгоритмов перед внедрением",
            "pl": "Audyt algorytmów przed wdrożeniem",
            "en": "Auditing algorithms before deployment",
        },
        summaries={
            "ru": "Почему точность модели на тестах не отменяет проверки данных и человеческого контроля.",
            "pl": "Dlaczego dokładność modelu w testach nie zastępuje kontroli danych i nadzoru człowieka.",
            "en": "Why high test accuracy does not replace data audits and human oversight.",
        },
        paragraphs=(
            "Cada vez más empresas utilizan sistemas automatizados para filtrar currículos o priorizar solicitudes de crédito. A pesar de que estas herramientas prometan rapidez y objetividad, los especialistas advierten de que heredan los sesgos presentes en los datos históricos.",
            "Si una organización no revisa periódicamente qué variables pesan más en la decisión, corre el riesgo de excluir sin motivo a determinados grupos de candidatos. Por ello, las auditorías independientes se han convertido en un requisito clave.",
            "En última instancia, la supervisión humana permite corregir errores antes de que afecten a las personas y refuerza la confianza en la tecnología.",
        ),
        glossary=(
            ("heredar sesgos", "наследовать предвзятость", "dziedziczyć uprzedzenia", "inherit biases"),
            ("correr el riesgo de", "рисковать", "narażać się na ryzyko", "run the risk of"),
            ("las variables", "переменные / факторы", "zmienne", "variables"),
            ("la auditoría independiente", "независимый аудит", "niezależny audyt", "independent audit"),
            ("la supervisión humana", "контроль со стороны человека", "nadzór człowieka", "human oversight"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "О чём предупреждают специалисты при использовании автоматических систем?",
                    "pl": "Przed czym ostrzegają eksperci przy używaniu systemów automatycznych?",
                    "en": "What do specialists warn about when using automated systems?",
                },
                options=(
                    "Que heredan los sesgos presentes en los datos históricos",
                    "Que nunca pueden procesar más de diez solicitudes",
                    "Que funcionan sin electricidad",
                ),
                correct=0,
                explanation={
                    "ru": "Они наследуют перекосы, присутствующие в исторических данных.",
                    "pl": "Dziedziczą uprzedzenia obecne w danych historycznych.",
                    "en": "They inherit biases present in historical training data.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Какой риск возникает без регулярной проверки факторов решения?",
                    "pl": "Jakie ryzyko powstaje bez regularnej kontroli czynników decyzji?",
                    "en": "What risk arises without regularly reviewing decision variables?",
                },
                options=(
                    "Excluir sin motivo a determinados grupos de candidatos",
                    "Aumentar demasiado el número de entrevistas",
                    "Perder el acceso a internet en la oficina",
                ),
                correct=0,
                explanation={
                    "ru": "Необоснованно отсеять отдельные группы кандидатов.",
                    "pl": "Bezpodstawnie wykluczyć określone grupy kandydatów.",
                    "en": "Unfairly excluding certain groups of applicants.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Какую роль играет контроль со стороны человека?",
                    "pl": "Jaką rolę odgrywa nadzór człowieka?",
                    "en": "What role does human oversight play?",
                },
                options=(
                    "Permite corregir errores a tiempo y refuerza la confianza en la tecnología",
                    "Sustituye por completo la necesidad de guardar datos",
                    "Hace que los procesos tarden el doble sin beneficio",
                ),
                correct=0,
                explanation={
                    "ru": "Позволяет вовремя исправлять ошибки и укрепляет доверие к технологиям.",
                    "pl": "Pozwala korygować błędy na czas i wzmacnia zaufanie do technologii.",
                    "en": "It catches errors early and strengthens trust in technology.",
                },
            ),
        ),
    ),
    SpanishReading(
        id="b2-evaluacion-carrera",
        level="B2",
        read_minutes=5,
        title_es="Preparar la entrevista de desarrollo profesional",
        titles={
            "ru": "Подготовка к карьерному обзору",
            "pl": "Przygotowanie do rozmowy rozwojowej",
            "en": "Preparing for a career review",
        },
        summaries={
            "ru": "Как представить свои результаты фактами, обсудить рост и не упустить новые роли.",
            "pl": "Jak przedstawić wyniki faktami, omówić rozwój i wykorzystać nowe szanse.",
            "en": "How to present achievements with evidence, discuss growth, and seize new roles.",
        },
        paragraphs=(
            "Muchas personas llegan a su evaluación anual confiando en que la dirección recuerde todos sus logros. Sin embargo, de haber recopilado ejemplos concretos durante el año, habrían defendido su candidatura con mucha mayor solidez.",
            "Llevar un registro breve con proyectos cerrados, mejoras medibles y problemas resueltos facilita una conversación constructiva. No obstante, también conviene escuchar qué competencias busca la empresa para el siguiente trimestre.",
            "Cuando ambas partes alinean expectativas con claridad, es más fácil asumir nuevas responsabilidades y negociar formación o ascenso.",
        ),
        glossary=(
            ("la evaluación anual", "ежегодная оценка работы", "roczna ocena pracy", "annual performance review"),
            ("con mayor solidez", "более убедительно / основательно", "bardziej przekonująco", "more solidly"),
            ("mejoras medibles", "измеримые улучшения", "mierzalne usprawnienia", "measurable improvements"),
            ("alinear expectativas", "согласовать ожидания", "uzgodnić oczekiwania", "align expectations"),
            ("asumir responsabilidades", "брать на себя ответственность", "przejmować odpowiedzialność", "take on responsibilities"),
        ),
        questions=(
            ReadingQuestion(
                id="q1",
                prompt={
                    "ru": "Что помогло бы сотрудникам убедительнее защитить свою кандидатуру?",
                    "pl": "Co pomogłoby pracownikom solidniej obronić swoją kandydaturę?",
                    "en": "What would have helped employees make a stronger case?",
                },
                options=(
                    "Haber recopilado ejemplos concretos durante el año",
                    "Evitar hablar de proyectos cerrados",
                    "Esperar a que la dirección adivine sus metas",
                ),
                correct=0,
                explanation={
                    "ru": "Собранные в течение года конкретные примеры достижений.",
                    "pl": "Zebrane w ciągu roku konkretne przykłady osiągnięć.",
                    "en": "Having collected concrete examples throughout the year.",
                },
            ),
            ReadingQuestion(
                id="q2",
                prompt={
                    "ru": "Что ещё важно сделать помимо показа своих результатов?",
                    "pl": "Co jeszcze warto zrobić poza przedstawieniem wyników?",
                    "en": "What else matters besides presenting your results?",
                },
                options=(
                    "Escuchar qué competencias busca la empresa para el siguiente trimestre",
                    "Rechazar cualquier formación adicional",
                    "Cambiar de equipo sin avisar",
                ),
                correct=0,
                explanation={
                    "ru": "Услышать, какие компетенции компания ищет на следующий квартал.",
                    "pl": "Wysłuchać, jakich kompetencji firma szuka w kolejnym kwartale.",
                    "en": "Listening to which skills the company needs next quarter.",
                },
            ),
            ReadingQuestion(
                id="q3",
                prompt={
                    "ru": "Что становится проще, когда ожидания сторон согласованы?",
                    "pl": "Co staje się prostsze, gdy oczekiwania stron są uzgodnione?",
                    "en": "What becomes easier once expectations are clearly aligned?",
                },
                options=(
                    "Asumir nuevas responsabilidades y negociar formación o ascenso",
                    "Eliminar todas las reuniones de equipo",
                    "Reducir el número de proyectos activos a cero",
                ),
                correct=0,
                explanation={
                    "ru": "Брать новые задачи и обсуждать обучение или повышение.",
                    "pl": "Przejmowanie nowych zadań i rozmowy o szkoleniu lub awansie.",
                    "en": "Taking on new responsibilities and negotiating training or promotion.",
                },
            ),
        ),
    ),
)

BY_ID: dict[str, SpanishReading] = {item.id: item for item in READINGS}
LEVELS: tuple[str, ...] = ("A1", "A2", "B1", "B2")

COPY = {
    "ru": {
        "section_title": "Чтение A1–B2",
        "section_summary": "Короткие тексты на испанском с озвучкой, словарём и проверкой понимания.",
        "open_library": "Открыть библиотеку чтения",
        "library_title": "Чтение на испанском",
        "library_lead": "Тексты с озвучкой и вопросами.",
        "back_to_learn": "К урокам испанского",
        "back_to_library": "Ко всем текстам",
        "all_levels": "Все уровни",
        "level_filter": "Уровень чтения",
        "minutes": "мин",
        "completed_badge": "Прочитано",
        "completed_texts": "Прочитанные тексты",
        "progress": "Прочитано {completed} из {total}",
        "open_text": "Читать текст",
        "listen": "Слушать текст",
        "stop": "Остановить",
        "playback_speed": "Скорость озвучки",
        "result_title": "Результат",
        "review_answers": "Разбор ответов",
        "speed_normal": "1×",
        "speed_slow": "0.85×",
        "speech_unavailable": "Озвучка браузера недоступна на этом устройстве.",
        "glossary_title": "Словарь к тексту",
        "quiz_title": "Проверка понимания",
        "check_answers": "Проверить ответы",
        "retry": "Пройти ещё раз",
        "score_passed": "Отлично! Верно {correct} из {total}. Текст отмечен как прочитанный.",
        "score_retry": "Верно {correct} из {total}. Загляни в текст и словарь и попробуй ещё раз.",
        "missing_answers": "Ответь на все вопросы, чтобы проверить понимание.",
        "correct_label": "Верно",
        "correct_answers": "Верные ответы",
        "wrong_label": "Правильный ответ:",
        "next_reading": "Следующий текст",
        "card_cta_done": "Перечитать",
    },
    "pl": {
        "section_title": "Czytanie A1–B2",
        "section_summary": "Krótkie teksty po hiszpańsku z odsłuchem, słowniczkiem i sprawdzianem zrozumienia.",
        "open_library": "Otwórz bibliotekę czytania",
        "library_title": "Czytanie po hiszpańsku",
        "library_lead": "Teksty z nagraniami i pytaniami.",
        "back_to_learn": "Wróć do lekcji hiszpańskiego",
        "back_to_library": "Wszystkie teksty",
        "all_levels": "Wszystkie poziomy",
        "level_filter": "Poziom czytania",
        "minutes": "min",
        "completed_badge": "Przeczytano",
        "completed_texts": "Przeczytane teksty",
        "progress": "Przeczytano {completed} z {total}",
        "open_text": "Czytaj tekst",
        "listen": "Posłuchaj tekstu",
        "stop": "Zatrzymaj",
        "playback_speed": "Tempo odtwarzania",
        "result_title": "Wynik",
        "review_answers": "Omówienie odpowiedzi",
        "speed_normal": "1×",
        "speed_slow": "0.85×",
        "speech_unavailable": "Synteza mowy w przeglądarce jest niedostępna na tym urządzeniu.",
        "glossary_title": "Słowniczek do tekstu",
        "quiz_title": "Sprawdzenie zrozumienia",
        "check_answers": "Sprawdź odpowiedzi",
        "retry": "Spróbuj ponownie",
        "score_passed": "Świetnie! Poprawne odpowiedzi: {correct} z {total}. Tekst zapisany jako przeczytany.",
        "score_retry": "Poprawne odpowiedzi: {correct} z {total}. Sprawdź tekst i słowniczek i spróbuj ponownie.",
        "missing_answers": "Odpowiedz na wszystkie pytania, aby sprawdzić zrozumienie.",
        "correct_label": "Dobrze",
        "correct_answers": "Poprawne odpowiedzi",
        "wrong_label": "Poprawna odpowiedź:",
        "next_reading": "Następny tekst",
        "card_cta_done": "Przeczytaj ponownie",
    },
    "en": {
        "section_title": "Reading A1–B2",
        "section_summary": "Short Spanish texts with audio playback, glossary, and comprehension checks.",
        "open_library": "Open reading library",
        "library_title": "Spanish reading",
        "library_lead": "Texts with audio and questions.",
        "back_to_learn": "Back to Spanish lessons",
        "back_to_library": "All texts",
        "all_levels": "All levels",
        "level_filter": "Reading level",
        "minutes": "min",
        "completed_badge": "Read",
        "completed_texts": "Completed texts",
        "progress": "Read {completed} of {total}",
        "open_text": "Read text",
        "listen": "Listen to text",
        "stop": "Stop",
        "playback_speed": "Playback speed",
        "result_title": "Result",
        "review_answers": "Answer review",
        "speed_normal": "1×",
        "speed_slow": "0.85×",
        "speech_unavailable": "Browser speech playback is unavailable on this device.",
        "glossary_title": "Text glossary",
        "quiz_title": "Comprehension check",
        "check_answers": "Check answers",
        "retry": "Try again",
        "score_passed": "Great job! {correct} of {total} correct. Marked as read.",
        "score_retry": "{correct} of {total} correct. Review the text and glossary and try again.",
        "missing_answers": "Answer all questions to check your understanding.",
        "correct_label": "Correct",
        "correct_answers": "Correct answers",
        "wrong_label": "Correct answer:",
        "next_reading": "Next text",
        "card_cta_done": "Read again",
    },
}


def _copy() -> dict[str, str]:
    return COPY.get(interface_language(), COPY["ru"])


READING_BY_MISSION = {
    "cafe": "a1-en-el-cafe", "a1-restaurant": "a1-en-el-cafe", "shopping": "a1-mercado",
    "introductions": "a1-mi-dia", "a1-family": "a1-mi-familia", "directions": "a1-el-metro",
    "time-transport": "a1-el-metro", "a1-hotel": "a1-en-el-hotel", "a1-pharmacy": "a1-la-farmacia",
    "a1-weather-plans": "a1-el-tiempo", "a1-numbers-prices": "a1-mercado",
    "a2-weekend-plans": "a2-fin-de-semana", "a2-doctor-appointment": "a2-consulta-medica",
    "a2-apartment-repair": "a2-piso-nuevo", "a2-restaurant-allergy": "a2-cena-amigos",
    "b1-job-interview": "b1-cambio-profesional", "b1-rental-contract": "b1-alquiler-compartido",
    "b1-bank-mortgage": "b1-hipoteca-clara", "b1-volunteer-community": "b1-voluntariado-barrio",
    "b1-doctor-specialist": "b1-consulta-especialista", "b1-car-rental": "b1-coche-alquiler",
    "b2-media-factcheck": "b2-etica-algoritmos", "b2-sustainability-report": "b2-energia-renovable",
    "b2-team-conflict": "b2-trabajo-intergeneracional",
    "b2-urban-mobility": "b2-movilidad-urbana", "b2-consumer-rights": "b2-derechos-consumo",
    "b2-ai-ethics": "b2-etica-datos", "b2-career-feedback": "b2-evaluacion-carrera",
}


def related_lesson_reading(lesson_id, *, completed_ids=(), origin=None):
    reading = BY_ID.get(READING_BY_MISSION.get(lesson_id))
    if reading is None or reading.id in completed_ids:
        return None
    label = {"ru": "Чтение", "pl": "Czytanie", "en": "Reading"}.get(interface_language(), "Чтение")
    return {
        "url": reverse("spanish-reading-detail", args=[reading.id]) + reading_query(level=reading.level, origin=origin),
        "label": f"{label} · {reading.title_es}",
    }


def pending_lesson_reading(request, lesson_id, remote=None, *, origin=None):
    if lesson_id not in READING_BY_MISSION:
        return None
    return related_lesson_reading(lesson_id, completed_ids=completed_reading_ids(request, remote), origin=origin)


def linked_reading_origin(params, reading):
    def resolve(origin):
        from polskiflow.spanish_lessons import BY_ID as MISSIONS

        lesson = MISSIONS.get(origin.item_id)
        if lesson is None or READING_BY_MISSION.get(lesson.id) != reading.id:
            return None
        summary_url = reverse(lesson.route) + "?phase=done"
        if origin.kind == "lesson" and not origin.variant:
            return {"back": summary_url, "summary": summary_url}
        if origin.kind == "drill":
            from polskiflow.spanish_interactive import _exercise_url, _lesson_kinds

            if origin.variant in _lesson_kinds(lesson):
                return {
                    "back": _exercise_url(lesson.id, kind=origin.variant, from_lesson=True),
                    "summary": summary_url,
                }
        return None

    return reading_origin(params, resolve)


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


def _reading_query(level: str, **context: str) -> str:
    params = {"level": level, **context} if level else context
    return "?" + urlencode(params) if params else ""


@never_cache
@require_browser_user
@require_safe
def spanish_reading_library(request):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        raise Http404
    if active_code(request.supabase_user) != "es":
        return redirect("learn-hub")
    from polskiflow.spanish_level import spanish_level_preference
    preferred_level = spanish_level_preference(request)
    selected_level = preferred_level or request.GET.get("level", "").strip().upper()
    if selected_level not in LEVELS:
        selected_level = ""
    copy = _copy()
    done_ids = completed_reading_ids(request)
    level_suffix = _reading_query(selected_level)
    items = []
    for reading in READINGS:
        if selected_level and reading.level != selected_level:
            continue
        loc = reading.localized()
        completed = reading.id in done_ids
        item_query = _reading_query(selected_level, from_read="1") if completed else level_suffix
        items.append({
            **loc,
            "completed": completed,
            "url": reverse("spanish-reading-detail", kwargs={"reading_id": reading.id}) + item_query,
        })
    unread_items = [item for item in items if not item["completed"]]
    completed_items = [item for item in items if item["completed"]]
    visible_completed = len(completed_items)
    return_card = request.GET.get("at", "")
    open_completed = not unread_items or any(item["id"] == return_card for item in completed_items)
    return render(request, "spanish_reading_library.html", {
        "copy": copy,
        "levels": LEVELS,
        "selected_level": selected_level,
        "preferred_level": preferred_level,
        "readings": items,
        "unread_items": unread_items,
        "completed_items": completed_items,
        "open_completed": open_completed,
        "completed_count": visible_completed,
        "total_count": len(items),
        "progress_label": copy["progress"].format(completed=visible_completed, total=len(items)),
        "back_url": reverse("learn-hub") + level_suffix,
        "navigation_section_override": "learn",
    })


def grade_reading_quiz(questions: list[dict], answers: dict[str, int]) -> tuple[list[dict], int, bool]:
    """Grade a complete, validated reading attempt identically on web and native."""
    results = []
    for number, question in enumerate(questions, start=1):
        choice = answers[question["id"]]
        results.append({
            **question,
            "number": number,
            "selected_text": question["options"][choice],
            "selected": choice,
            "is_correct": choice == question["correct"],
            "correct_text": question["options"][question["correct"]],
        })
    correct = sum(row["is_correct"] for row in results)
    return results, correct, correct >= max(1, len(questions) - 1)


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

    copy = {
        **_copy(),
        "vocab_updated": {"ru": "Список повторения обновлён.", "pl": "Lista powtórek zaktualizowana.",
                          "en": "Review list updated."}.get(interface_language(), "Список повторения обновлён."),
    }
    localized = reading.localized()
    done_ids = completed_reading_ids(request)
    completed = reading.id in done_ids
    origin, linked_return = linked_reading_origin(request.GET, reading)
    from_read = completed and not origin and request.GET.get("from_read") == "1"

    submitted = False
    missing_answers = False
    passed = False
    correct_count = 0
    selected_answers: dict[str, int] = {}
    results: list[dict] = []
    local_done_to_write = None
    updated_mistakes: list[str] | None = None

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
            results, correct_count, passed = grade_reading_quiz(localized["questions"], selected_answers)
            from polskiflow.spanish_mistakes import (
                apply_reading_quiz_results,
                load_spanish_mistakes,
                mistake_key,
                sync_mistake_changes,
            )

            updated_mistakes = apply_reading_quiz_results(
                load_spanish_mistakes(request), reading.id, results
            )
            added = [mistake_key(reading.id, r["id"]) for r in results if not r["is_correct"]]
            removed = [mistake_key(reading.id, r["id"]) for r in results if r["is_correct"]]
            sync_mistake_changes(request, added=added, removed=removed)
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

    selected_level = request.GET.get("level", "").strip().upper()
    if selected_level != reading.level:
        selected_level = ""
    level_suffix = _reading_query(selected_level)
    detail_suffix = reading_query(level=selected_level, from_read="1" if from_read else "", origin=origin)
    library_url = reverse("spanish-reading-library") + level_suffix
    if from_read:
        library_url = (
            reverse("spanish-reading-library") + _reading_query(selected_level, at=reading.id)
            + f"#reading-card-{reading.id}"
        )
    catalogue = [item for item in READINGS if not selected_level or item.level == selected_level]
    index = next(i for i, item in enumerate(catalogue) if item.id == reading.id)
    # Stay in the displayed catalogue and skip completed texts, including on a second pass.
    candidates = catalogue[index + 1:] + catalogue[:index]
    next_reading = next((item for item in candidates if item.id not in done_ids), None)
    next_reading_data = None
    if next_reading:
        next_loc = next_reading.localized()
        next_reading_data = {
            "title": next_loc["title"],
            "title_es": next_loc["title_es"],
            "level": next_reading.level,
            "url": reverse("spanish-reading-detail", kwargs={"reading_id": next_reading.id}) + level_suffix,
        }

    score_banner = ""
    if submitted and not missing_answers:
        template_key = "score_passed" if passed else "score_retry"
        score_banner = copy[template_key].format(
            correct=correct_count, total=len(localized["questions"])
        )

    localized["questions"] = [
        {**question, "selected": selected_answers.get(question["id"])}
        for question in localized["questions"]
    ]
    from polskiflow.spanish_reading_vocab import COPY as VOCAB_COPY, reading_vocab_state

    saved = reading_vocab_state(request, reading.id, len(reading.glossary))
    glossary = {entry["term"]: entry for entry in localized["glossary"]}
    for index, entry in enumerate(glossary.values()):
        entry["vocab_url"] = reverse("spanish-reading-vocab-save", args=[reading.id, index]) + reading_query(origin=origin)
        entry["saved"] = saved[index]
    for paragraph in localized["annotated_paragraphs"]:
        for segment in paragraph:
            if "term" in segment:
                segment.update(glossary[segment["term"]])
    response = render(request, "spanish_reading_detail.html", {
        "vocab_copy": VOCAB_COPY.get(interface_language(), VOCAB_COPY["ru"]),
        "vocab_updated": request.GET.get("vocab") == "1",
        "vocab_level": selected_level,
        "quiz_draft_key": f"lingoflow:es-reading-draft:v1:{_owner_key(request)}:{reading.id}",
        "quiz_restored_copy": {
            "ru": "Ответы восстановлены", "pl": "Przywrócono odpowiedzi", "en": "Answers restored",
        }.get(interface_language(), "Ответы восстановлены"),
        "copy": copy,
        "reading": localized,
        "reading_audio": reading_audio_urls(reading.id),
        "reading_voice_locale": SPANISH_WEB_RULES.voice_locale,
        "completed": completed,
        "submitted": submitted,
        "missing_answers": missing_answers,
        "passed": passed,
        "score_banner": score_banner,
        "retry_url": request.path + detail_suffix,
        "results": results,
        "incorrect_results": [item for item in results if not item["is_correct"]],
        "correct_results": [item for item in results if item["is_correct"]],
        "next_reading": next_reading_data,
        "library_url": library_url,
        "reading_back_url": linked_return["back"] if linked_return else library_url,
        "reading_back_label": origin_label(origin.kind) if origin else copy["back_to_library"],
        "reading_summary_url": linked_return["summary"] if linked_return else "",
        "reading_summary_label": origin_label("lesson"),
        "learn_url": reverse("learn-hub") + level_suffix,
        "navigation_section_override": "learn",
    })
    if local_done_to_write is not None:
        _write_local(response, *local_done_to_write)
    if updated_mistakes is not None:
        from polskiflow.spanish_mistakes import write_spanish_mistakes

        write_spanish_mistakes(response, request, updated_mistakes)
    return response
