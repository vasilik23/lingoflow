"""Small, repeatable Italian web checkpoint; no checkpoint receipt or badge."""
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.italian_pilot import italian_pilot_course, italian_web_selected
from polskiflow.unit_checkpoints import grade_checkpoint


_COPY = {
    "ru": ("Проверка тем A1", "Ситуации из курса. Без таймера и без записи в прогресс.",
           "Проверить ответы", "Выбери один ответ в каждом вопросе.", "Твой результат",
           "Всё верно. Можно продолжать курс.", "Что стоит повторить", "Твой ответ", "Верный ответ",
           "К заданию", "Пройти ещё раз", "К практике", "Продолжить курс"),
    "pl": ("Sprawdź tematy A1", "Sytuacje z kursu. Bez limitu czasu i bez zapisu w postępach.",
           "Sprawdź odpowiedzi", "Wybierz po jednej odpowiedzi w każdym pytaniu.", "Twój wynik",
           "Wszystkie odpowiedzi są poprawne. Możesz kontynuować kurs.", "Co warto powtórzyć", "Twoja odpowiedź",
           "Poprawna odpowiedź", "Przejdź do zadania", "Spróbuj ponownie", "Wróć do ćwiczeń", "Kontynuuj kurs"),
    "en": ("A1 topic check", "Situations from the course. Untimed and not saved to progress.",
           "Check answers", "Choose one answer for each question.", "Your score",
           "All correct. You can continue the course.", "What to review", "Your answer", "Correct answer",
           "Open activity", "Try again", "Back to practice", "Continue course"),
}
_COPY_KEYS = ("title", "intro", "check", "invalid", "score", "success", "review", "your_answer",
              "correct_answer", "activity", "retry", "back", "continue_course")

# Positions deliberately vary; teach transfer to a mildly different situation.
_QUESTIONS = (
    ("cafe-takeaway", (
        ("Кафе", "Ты спешишь и хочешь взять чай с собой. Как ответить на «Qui o da portare via?»",
         "Da portare via значит «с собой». Qui значит «здесь»."),
        ("Kawiarnia", "Spieszysz się i chcesz wziąć herbatę na wynos. Jak odpowiesz na „Qui o da portare via?”",
         "Da portare via oznacza „na wynos”. Qui oznacza „tutaj”."),
        ("Café", "You’re in a hurry and want your tea to go. How do you answer ‘Qui o da portare via?’",
         "Da portare via means ‘to go’. Qui means ‘here’."),
    ), ("Qui, grazie.", "Da portare via, grazie.", "No, non prendo niente."), 1),
    ("station-ticket-dialogue", (
        ("Вокзал", "Тебе нужен билет в Болонью. Обратно ты поедешь на машине. Что сказать в кассе?",
         "Solo andata значит «только в одну сторону». Andata e ritorno значит «туда и обратно»."),
        ("Dworzec", "Potrzebujesz biletu do Bolonii. Wracasz samochodem. Co powiesz w kasie?",
         "Solo andata oznacza „tylko w jedną stronę”. Andata e ritorno to „tam i z powrotem”."),
        ("Train station", "You need a ticket to Bologna. You’re coming back by car. What do you say at the counter?",
         "Solo andata means ‘one way’. Andata e ritorno means ‘round trip’."),
    ), ("Un biglietto per Bologna, solo andata.", "Un biglietto per Bologna, andata e ritorno.",
        "Un biglietto da Bologna a Firenze."), 0),
    ("market-apples-dialogue", (
        ("Рынок", "Ты покупаешь груши. Наличных нет. Как спросить, можно ли оплатить картой?",
         "Con la carta значит «картой», in contanti — «наличными»."),
        ("Targ", "Kupujesz gruszki. Nie masz gotówki. Jak zapytasz, czy możesz zapłacić kartą?",
         "Con la carta oznacza „kartą”, a in contanti — „gotówką”."),
        ("Market", "You’re buying pears. You don’t have cash. How do you ask if you can pay by card?",
         "Con la carta means ‘by card’, while in contanti means ‘in cash’."),
    ), ("Posso pagare in contanti?", "Quanto costano le pere?", "Posso pagare con la carta?"), 2),
    ("directions-museum-dialogue", (
        ("Как пройти", "Ты ищешь аптеку. Прохожий говорит: «Vada dritto fino al semaforo. Poi giri a destra.» Как уточнить, куда нужно повернуть у светофора?",
         "A destra значит «направо», a sinistra — «налево». Dritto значит «прямо»."),
        ("Pytanie o drogę", "Szukasz apteki. Przechodzień mówi: „Vada dritto fino al semaforo. Poi giri a destra.” Jak sprawdzisz, czy dobrze rozumiesz, w którą stronę skręcić przy światłach?",
         "A destra oznacza „w prawo”, a sinistra — „w lewo”, a dritto — „prosto”."),
        ("Asking for directions", "You’re looking for a pharmacy. A passer-by says ‘Vada dritto fino al semaforo. Poi giri a destra.’ How do you confirm which way to turn at the lights?",
         "A destra means ‘right’, a sinistra means ‘left’, and dritto means ‘straight ahead’."),
    ), ("Al semaforo giro a sinistra, giusto?", "Al semaforo giro a destra, giusto?",
        "Al semaforo vado dritto, giusto?"), 1),
    ("hotel-check-in-dialogue", (
        ("В гостинице", "У тебя бронь на три ночи. Что сказать на стойке регистрации?",
         "Per tre notti — «на три ночи». Tre camere — «три номера»."),
        ("W hotelu", "Masz rezerwację na trzy noce. Co powiesz w recepcji?",
         "Per tre notti znaczy „na trzy noce”, a tre camere to „trzy pokoje”."),
        ("At the hotel", "You have a reservation for three nights. What do you say at reception?",
         "Per tre notti means ‘for three nights’. Tre camere means ‘three rooms’."),
    ), ("Ho una prenotazione per tre notti.", "Ho una prenotazione per due notti.",
        "Ho prenotato tre camere."), 0),
    ("doctor-symptom-dialogue", (
        ("На приёме у врача", "Со вчерашнего дня у тебя болит горло. Что сказать врачу?",
         "Mal di gola — боль в горле. Da ieri — «со вчерашнего дня»."),
        ("U lekarza", "Od wczoraj boli cię gardło. Co powiesz lekarzowi?",
         "Mal di gola to ból gardła. Da ieri znaczy „od wczoraj”."),
        ("At the doctor’s", "You’ve had a sore throat since yesterday. What do you tell the doctor?",
         "Mal di gola is a sore throat. Da ieri means ‘since yesterday’."),
    ), ("Ho mal di testa da ieri.", "Ho mal di gola da stamattina.", "Ho mal di gola da ieri."), 2),
    ("reading-introductions", (
        ("Знакомство", "Кьяра говорит: «Sono di Bari, ma abito a Genova.» Где она сейчас живёт?",
         "Sono di Bari — «я из Бари». Abito a Genova — «я живу в Генуе»."),
        ("Przedstawianie się", "Chiara mówi: „Sono di Bari, ma abito a Genova.” Gdzie teraz mieszka?",
         "Sono di Bari znaczy „jestem z Bari”. Abito a Genova znaczy „mieszkam w Genui”."),
        ("Introductions", "Chiara says ‘Sono di Bari, ma abito a Genova.’ Where does she live now?",
         "Sono di Bari means ‘I’m from Bari’. Abito a Genova means ‘I live in Genoa’."),
    ), ("A Bari.", "A Roma.", "A Genova."), 2),
    ("daily-routine-dialogue", (
        ("Мой день", "Томмазо говорит: «Mi alzo alle sei e faccio colazione alle sette.» Во сколько он встаёт?",
         "Mi alzo — «я встаю». Alle sei — «в шесть»."),
        ("Mój dzień", "Tommaso mówi: „Mi alzo alle sei e faccio colazione alle sette.” O której wstaje?",
         "Mi alzo znaczy „wstaję”. Alle sei znaczy „o szóstej”."),
        ("My day", "Tommaso says ‘Mi alzo alle sei e faccio colazione alle sette.’ What time does he get up?",
         "Mi alzo means ‘I get up’. Alle sei means ‘at six’."),
    ), ("Alle sette.", "Alle sei.", "Alle otto."), 1),
    ("clothes-size-dialogue", (
        ("В магазине одежды", "Ты хочешь примерить футболку и ищешь примерочную. Что спросить?",
         "Dov’è il camerino? — «Где примерочная?». Quanto costa? — вопрос о цене."),
        ("W sklepie odzieżowym", "Chcesz przymierzyć koszulkę i szukasz przymierzalni. O co zapytasz?",
         "Dov’è il camerino? znaczy „Gdzie jest przymierzalnia?”. Quanto costa? to pytanie o cenę."),
        ("At the clothes shop", "You want to try on a T-shirt and need the fitting room. What do you ask?",
         "Dov’è il camerino? means ‘Where is the fitting room?’ Quanto costa? asks about the price."),
    ), ("Quanto costa?", "Dov’è il camerino?", "Avete la taglia M?"), 1),
    ("restaurant-dialogue", (
        ("В ресторане", "Ужин закончился, и ты хочешь оплатить заказ. Что сказать официанту?",
         "Il conto — счёт, il menù — меню."),
        ("W restauracji", "Kolacja się skończyła i chcesz zapłacić. Co powiesz kelnerowi?",
         "Il conto to rachunek, a il menù to menu."),
        ("At the restaurant", "You’ve finished dinner and want to pay. What do you say to the waiter?",
         "Il conto is the bill, while il menù is the menu."),
    ), ("Un tavolo per due, per favore.", "Il menù, per favore.", "Il conto, per favore."), 2),
)


def _locale():
    return (get_language() or "ru").split("-", 1)[0]


def italian_checkpoint_title():
    return _COPY.get(_locale(), _COPY["en"])[0]


def _questions():
    lang = {"ru": 0, "pl": 1, "en": 2}.get(_locale(), 2)
    result = []
    for pos, (lesson, translations, options, correct) in enumerate(_QUESTIONS, 1):
        subject, prompt, explanation = translations[lang]
        result.append({
            "key": f"q{pos}", "subject": subject, "prompt": prompt, "options": options,
            "correct": correct, "explanation": explanation,
            "lesson_url": reverse("italian-pilot-activity", args=(lesson,)),
        })
    return result


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@require_browser_user
def italian_checkpoint(request):
    if not italian_web_selected(request):
        raise Http404

    questions = _questions()
    answers = {}
    if request.method == "POST":
        for question in questions:
            key = question["key"]
            raw = request.POST.getlist(key)
            if len(raw) == 1 and raw[0] in {str(x) for x in range(len(question["options"]))}:
                answers[key] = int(raw[0])

    incomplete = request.method == "POST" and len(answers) != len(questions)
    graded = request.method == "POST" and not incomplete
    mistakes = []
    score = None
    if graded:
        result = grade_checkpoint(questions, answers)
        score = result["score"]
        mistakes = [{**item, "given": item["options"][item["selected"]]}
                    for item in result["questions"] if not item["valid"]]
    else:
        questions = [{**q, "selected": answers.get(q["key"])} for q in questions]

    from polskiflow.package_level import package_course_level

    labels = dict(zip(_COPY_KEYS, _COPY.get(_locale(), _COPY["en"]), strict=True))
    response = render(request, "italian_topic_check.html", {
        "labels": labels, "questions": questions, "graded": graded, "incomplete": incomplete,
        "score": score, "mistakes": mistakes, "navigation_section_override": "practice",
        "course_title": italian_pilot_course().localized_title,
        "selected_level": package_course_level(request, "it-pilot") or "A1",
    }, status=400 if incomplete else 200)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
