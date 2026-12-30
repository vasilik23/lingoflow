"""Quick 8-question A1-B2 level orientation for Italian and English web courses."""
from dataclasses import dataclass

from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.english_course import ENGLISH_COURSE_ID, english_course_enabled
from polskiflow.italian_pilot import ITALIAN_PILOT_ID
from polskiflow.spanish_diagnostic import COPY as BASE_COPY
from polskiflow.study_mode import active_web_code


@dataclass(frozen=True)
class DiagnosticQuestion:
    id: str
    level: str
    prompt: dict[str, str]
    sentence: str
    options: tuple[str, ...]
    correct: int
    explanation: dict[str, str]


ITALIAN_QUESTIONS: tuple[DiagnosticQuestion, ...] = (
    DiagnosticQuestion(
        id="it_a1_1", level="A1",
        prompt={"ru": "Выбери правильную форму глагола:", "pl": "Wybierz właściwą formę czasownika:", "en": "Choose the right verb form:"},
        sentence="Io ___ un caffè, per favore.",
        options=("vorrei", "vuole", "vogliamo", "avete"),
        correct=0,
        explanation={"ru": "Для вежливой просьбы от первого лица используется «vorrei».",
                     "pl": "Do uprzejmej prośby w 1. osobie służy forma «vorrei».",
                     "en": "For a polite 1st-person request, use “vorrei”."},
    ),
    DiagnosticQuestion(
        id="it_a1_2", level="A1",
        prompt={"ru": "Выбери правильный предлог:", "pl": "Wybierz właściwy przyimek:", "en": "Choose the right preposition:"},
        sentence="Il treno parte ___ binario quattro.",
        options=("dal", "nel", "con", "per"),
        correct=0,
        explanation={"ru": "Отправление с платформы: «dal binario» (da + il).",
                     "pl": "Odjazd z peronu: «dal binario» (da + il).",
                     "en": "Departing from a platform uses “dal binario” (da + il)."},
    ),
    DiagnosticQuestion(
        id="it_a2_1", level="A2",
        prompt={"ru": "Выбери форму прошедшего времени:", "pl": "Wybierz formę czasu przeszłego:", "en": "Choose the past-tense form:"},
        sentence="Ieri sera noi ___ al cinema insieme.",
        options=("siamo andati", "abbiamo andato", "andavamo", "andiamo"),
        correct=0,
        explanation={"ru": "Глагол «andare» в passato prossimo спрягается с «essere»: «siamo andati».",
                     "pl": "Czasownik «andare» w passato prossimo łączy się z «essere»: «siamo andati».",
                     "en": "In passato prossimo, “andare” takes “essere”: “siamo andati”."},
    ),
    DiagnosticQuestion(
        id="it_a2_2", level="A2",
        prompt={"ru": "Выбери подходящее слово:", "pl": "Wybierz odpowiednie słowo:", "en": "Choose the matching word:"},
        sentence="Vorrei ___ un tavolo per quattro persone.",
        options=("prenotare", "pagare", "cucinare", "aspettare"),
        correct=0,
        explanation={"ru": "Забронировать столик — «prenotare un tavolo».",
                     "pl": "Zarezerwować stolik — «prenotare un tavolo».",
                     "en": "To book a table is “prenotare un tavolo”."},
    ),
    DiagnosticQuestion(
        id="it_b1_1", level="B1",
        prompt={"ru": "Выбери правильную связку:", "pl": "Wybierz właściwy spójnik:", "en": "Choose the right connector:"},
        sentence="___ piovesse forte, siamo usciti a fare una passeggiata.",
        options=("Sebbene", "Perché", "Quindi", "Mentre"),
        correct=0,
        explanation={"ru": "«Sebbene» (хотя) вводит уступку и требует congiuntivo («piovesse»).",
                     "pl": "«Sebbene» (chociaż) wprowadza zdanie przyzwolone z congiuntivo.",
                     "en": "“Sebbene” (although) introduces a concession with the subjunctive."},
    ),
    DiagnosticQuestion(
        id="it_b1_2", level="B1",
        prompt={"ru": "Выбери подходящее выражение:", "pl": "Wybierz właściwe wyrażenie:", "en": "Choose the right expression:"},
        sentence="Potrebbe darmi una mano ___ questa valigia?",
        options=("a portare", "di portare", "portando", "per portato"),
        correct=0,
        explanation={"ru": "Конструкция «dare una mano a + инфинитив» означает «помочь сделать что-то».",
                     "pl": "Konstrukcja «dare una mano a + bezokolicznik» znaczy «pomóc coś zrobić».",
                     "en": "“Dare una mano a + infinitive” means to help do something."},
    ),
    DiagnosticQuestion(
        id="it_b2_1", level="B2",
        prompt={"ru": "Выбери правильную форму в условном периоде:", "pl": "Wybierz właściwą formę w trybie warunkowym:", "en": "Choose the conditional form:"},
        sentence="Se avessimo letto il contratto prima, non ___ questo problema.",
        options=("avremmo avuto", "abbiamo avuto", "avremo", "avessimo"),
        correct=0,
        explanation={"ru": "Нереальное условие в прошлом: congiuntivo trapassato + condizionale passato («avremmo avuto»).",
                     "pl": "Nierealny warunek w przeszłości: congiuntivo trapassato + condizionale passato.",
                     "en": "Past unreal conditional pairs congiuntivo trapassato with condizionale passato."},
    ),
    DiagnosticQuestion(
        id="it_b2_2", level="B2",
        prompt={"ru": "Выбери точное слово для делового контекста:", "pl": "Wybierz dokładne słowo w kontekście biznesowym:", "en": "Choose the precise formal word:"},
        sentence="La trasparenza dei criteri ___ la fiducia degli utenti.",
        options=("rafforza", "rallenta", "annulla", "evita"),
        correct=0,
        explanation={"ru": "«Rafforzare la fiducia» — укреплять доверие.",
                     "pl": "«Rafforzare la fiducia» — wzmacniać zaufanie.",
                     "en": "“Rafforzare la fiducia” means to strengthen trust."},
    ),
)

ENGLISH_QUESTIONS: tuple[DiagnosticQuestion, ...] = (
    DiagnosticQuestion(
        id="en_a1_1", level="A1",
        prompt={"ru": "Выбери правильную форму глагола:", "pl": "Wybierz właściwą formę czasownika:", "en": "Choose the right verb form:"},
        sentence="She ___ in London with her sister.",
        options=("lives", "live", "living", "is live"),
        correct=0,
        explanation={"ru": "В Present Simple с «she» глагол получает окончание -s: «lives».",
                     "pl": "W Present Simple z «she» czasownik ma końcówkę -s: «lives».",
                     "en": "In the present simple, 3rd person singular takes -s: “lives”."},
    ),
    DiagnosticQuestion(
        id="en_a1_2", level="A1",
        prompt={"ru": "Выбери правильный предлог времени:", "pl": "Wybierz właściwy przyimek czasu:", "en": "Choose the right preposition of time:"},
        sentence="Breakfast is served ___ seven to ten.",
        options=("from", "at", "in", "on"),
        correct=0,
        explanation={"ru": "Диапазон времени задаётся связкой «from ... to ...».",
                     "pl": "Przedział czasu wyraża konstrukcja «from ... to ...».",
                     "en": "Time ranges use “from ... to ...”."},
    ),
    DiagnosticQuestion(
        id="en_a2_1", level="A2",
        prompt={"ru": "Выбери форму прошедшего времени:", "pl": "Wybierz formę czasu przeszłego:", "en": "Choose the past-tense form:"},
        sentence="We ___ a table at the Italian restaurant yesterday.",
        options=("booked", "book", "have book", "booking"),
        correct=0,
        explanation={"ru": "С указателем времени «yesterday» используется Past Simple: «booked».",
                     "pl": "Z określeniem «yesterday» używamy Past Simple: «booked».",
                     "en": "With a finished past time “yesterday”, use past simple “booked”."},
    ),
    DiagnosticQuestion(
        id="en_a2_2", level="A2",
        prompt={"ru": "Выбери правильную форму:", "pl": "Wybierz właściwą formę:", "en": "Choose the right form:"},
        sentence="I have had a sore throat ___ Monday.",
        options=("since", "for", "from", "during"),
        correct=0,
        explanation={"ru": "С точкой отсчёта («Monday») в Present Perfect используется «since».",
                     "pl": "Z punktem początkowym («Monday») w Present Perfect używamy «since».",
                     "en": "Use “since” with a starting point in time."},
    ),
    DiagnosticQuestion(
        id="en_b1_1", level="B1",
        prompt={"ru": "Выбери правильное слово:", "pl": "Wybierz właściwe słowo:", "en": "Choose the right word:"},
        sentence="Could you let me know when the deposit ___?",
        options=("is returned", "returns", "returned", "has return"),
        correct=0,
        explanation={"ru": "Депозит возвращают (страдательный залог): «is returned».",
                     "pl": "Kaucja jest zwracana (strona bierna): «is returned».",
                     "en": "The deposit is returned (present passive)."},
    ),
    DiagnosticQuestion(
        id="en_b1_2", level="B1",
        prompt={"ru": "Выбери подходящую связку:", "pl": "Wybierz właściwy spójnik:", "en": "Choose the right connector:"},
        sentence="___ the tight deadline, the team delivered the redesign on time.",
        options=("Despite", "Although", "Because", "Unless"),
        correct=0,
        explanation={"ru": "После «Despite» идёт существительное или именная группа («the tight deadline»).",
                     "pl": "Po «Despite» występuje rzeczownik lub grupa imienna.",
                     "en": "“Despite” is followed by a noun phrase rather than a full clause."},
    ),
    DiagnosticQuestion(
        id="en_b2_1", level="B2",
        prompt={"ru": "Выбери правильную форму условного предложения:", "pl": "Wybierz właściwą formę zdania warunkowego:", "en": "Choose the conditional form:"},
        sentence="Had we known about the delay earlier, we ___ an earlier train.",
        options=("would have taken", "will take", "took", "would take"),
        correct=0,
        explanation={"ru": "Инверсия 3-го типа («Had we known...») требует «would have + V3».",
                     "pl": "Inwersja w 3. trybie warunkowym wymaga «would have + V3».",
                     "en": "Third-conditional inversion (“Had we known...”) pairs with “would have taken”."},
    ),
    DiagnosticQuestion(
        id="en_b2_2", level="B2",
        prompt={"ru": "Выбери точное слово по смыслу:", "pl": "Wybierz trafne słowo kontekstowe:", "en": "Choose the precise contextual word:"},
        sentence="Independent audits help prevent ___ in supply chains.",
        options=("greenwashing", "hospitality", "commuting", "sightseeing"),
        correct=0,
        explanation={"ru": "«Greenwashing» — введение в заблуждение заявлениями об экологичности.",
                     "pl": "«Greenwashing» — wprowadzanie w błąd pozorami ekologii.",
                     "en": "“Greenwashing” means misleading sustainability claims."},
    ),
)

_COURSE_META = {
    ITALIAN_PILOT_ID: {
        "questions": ITALIAN_QUESTIONS,
        "lang": "it",
        "route": "italian-diagnostic",
        "title": {"ru": "Диагностика итальянского", "pl": "Diagnostyka włoskiego", "en": "Italian level check"},
        "eyebrow": {"ru": "Итальянский · A1–B2", "pl": "Włoski · A1–B2", "en": "Italian · A1–B2"},
        "back": {"ru": "К курсу итальянского", "pl": "Wróć do włoskiego", "en": "Back to Italian course"},
    },
    ENGLISH_COURSE_ID: {
        "questions": ENGLISH_QUESTIONS,
        "lang": "en",
        "route": "english-diagnostic",
        "title": {"ru": "Диагностика английского", "pl": "Diagnostyka angielskiego", "en": "English level check"},
        "eyebrow": {"ru": "Английский · A1–B2", "pl": "Angielski · A1–B2", "en": "English · A1–B2"},
        "back": {"ru": "К курсу английского", "pl": "Wróć do angielskiego", "en": "Back to English course"},
    },
}


def evaluate_package_diagnostic(questions, answers: dict[str, int]) -> dict:
    by_level = {"A1": 0, "A2": 0, "B1": 0, "B2": 0}
    total_correct = 0
    details = []
    for q in questions:
        chosen = answers.get(q.id)
        is_correct = chosen == q.correct
        if is_correct:
            by_level[q.level] += 1
            total_correct += 1
        details.append({
            "question": q,
            "chosen": chosen,
            "is_correct": is_correct,
            "correct_text": q.options[q.correct],
        })
    if by_level["A1"] < 2:
        recommended = "A1"
    elif by_level["A2"] < 2:
        recommended = "A2"
    elif by_level["B1"] < 2:
        recommended = "B1"
    elif by_level["B2"] >= 1:
        recommended = "B2"
    else:
        recommended = "B1"
    return {
        "score": total_correct,
        "total": len(questions),
        "by_level": by_level,
        "recommended_level": recommended,
        "details": details,
    }


def _package_diagnostic(request, course_id):
    if request.supabase_user is None:
        return redirect("login")
    if course_id == ENGLISH_COURSE_ID and not english_course_enabled():
        return redirect("learn-hub")
    if active_web_code(request) != course_id:
        return redirect("learn-hub")

    meta = _COURSE_META[course_id]
    questions_bank = meta["questions"]
    lang = (get_language() or "ru").split("-", 1)[0].lower()
    copy = dict(BASE_COPY.get(lang, BASE_COPY["ru"]))
    copy["title"] = meta["title"].get(lang, meta["title"]["ru"])
    copy["eyebrow"] = meta["eyebrow"].get(lang, meta["eyebrow"]["ru"])
    copy["back"] = meta["back"].get(lang, meta["back"]["ru"])
    copy["apply_level"] = {
        "ru": "Применить уровень {level}",
        "pl": "Ustaw poziom {level}",
        "en": "Use level {level}",
    }.get(lang, "Применить уровень {level}")

    selected: dict[str, int] = {}
    result = None
    first_missing = None
    if request.method == "POST":
        for q in questions_bank:
            raw = request.POST.get(q.id)
            valid = {str(idx): idx for idx in range(len(q.options))}
            if raw in valid:
                selected[q.id] = valid[raw]
        if len(selected) < len(questions_bank):
            first_missing = next(q.id for q in questions_bank if q.id not in selected)
        else:
            raw_result = evaluate_package_diagnostic(questions_bank, selected)
            rec = raw_result["recommended_level"]
            result = {
                **raw_result,
                "title": copy["result_title"].format(level=rec),
                "score_line": copy["score_line"].format(score=raw_result["score"], total=raw_result["total"]),
                "apply_level_label": copy["apply_level"].format(level=rec),
                "details": [
                    {
                        "id": d["question"].id,
                        "level": d["question"].level,
                        "sentence": d["question"].sentence,
                        "is_correct": d["is_correct"],
                        "correct_text": d["correct_text"],
                        "explanation": d["question"].explanation.get(lang, d["question"].explanation["ru"]),
                    }
                    for d in raw_result["details"]
                ],
            }

    import random

    def _shuffled_options(q):
        pairs = list(enumerate(q.options))
        random.Random(f"{course_id}:{q.id}").shuffle(pairs)
        return pairs

    questions = [
        {
            "id": q.id,
            "level": q.level,
            "prompt": q.prompt.get(lang, q.prompt["ru"]),
            "sentence": q.sentence,
            "options": _shuffled_options(q),
            "selected": selected.get(q.id),
        }
        for q in questions_bank
    ]
    return render(
        request,
        "package_diagnostic.html",
        {
            "course_id": course_id,
            "course_lang": meta["lang"],
            "diagnostic_route": meta["route"],
            "copy": copy,
            "questions": questions,
            "result": result,
            "first_missing": first_missing,
            "back_url": reverse("learn-hub"),
            "navigation_section_override": "learn",
        },
    )


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def italian_diagnostic(request):
    return _package_diagnostic(request, ITALIAN_PILOT_ID)


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def english_diagnostic(request):
    return _package_diagnostic(request, ENGLISH_COURSE_ID)
