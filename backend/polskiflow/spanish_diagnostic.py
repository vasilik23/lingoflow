"""Short A1-B2 Spanish placement diagnostic (8 questions, stateless, localized RU/PL/EN)."""

from dataclasses import dataclass

from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.spanish_lessons import interface_language


@dataclass(frozen=True)
class DiagnosticQuestion:
    id: str
    level: str
    prompt: dict[str, str]
    sentence: str
    options: tuple[str, ...]
    correct: int
    explanation: dict[str, str]


QUESTIONS: tuple[DiagnosticQuestion, ...] = (
    DiagnosticQuestion(
        id="q1",
        level="A1",
        prompt={
            "ru": "Выбери верный глагол для местоположения:",
            "pl": "Wybierz właściwy czasownik określający położenie:",
            "en": "Choose the right verb for location:",
        },
        sentence="Perdone, ¿dónde ___ la estación de tren?",
        options=("es", "está", "son"),
        correct=1,
        explanation={
            "ru": "Для местоположения мест и предметов в испанском используется глагол estar: ¿dónde está…?",
            "pl": "Do określenia położenia miejsc używamy czasownika estar: ¿dónde está…?",
            "en": "Use estar for the physical location of places: ¿dónde está…?",
        },
    ),
    DiagnosticQuestion(
        id="q2",
        level="A1",
        prompt={
            "ru": "Как вежливо заказать кофе в кафе?",
            "pl": "Jak uprzejmie zamówić kawę w kawiarni?",
            "en": "How do you politely order coffee in a cafe?",
        },
        sentence="Buenos días, ___ un café con leche, por favor.",
        options=("quisiera", "hablo", "tengo frío"),
        correct=0,
        explanation={
            "ru": "Quisiera («я бы хотел/а») — вежливая базовая форма заказа.",
            "pl": "Quisiera („chciałbym/chciałabym”) to uprzejma forma zamówienia.",
            "en": "Quisiera ('I would like') is a polite everyday way to order.",
        },
    ),
    DiagnosticQuestion(
        id="q3",
        level="A2",
        prompt={
            "ru": "Выбери правильную форму прошедшего времени (вчера):",
            "pl": "Wybierz właściwą formę czasu przeszłego (wczoraj):",
            "en": "Choose the correct past tense form (yesterday):",
        },
        sentence="Ayer ___ al médico porque tenía fiebre.",
        options=("voy", "fui", "iré"),
        correct=1,
        explanation={
            "ru": "Завершённое действие в конкретный момент в прошлом (ayer) требует pretérito indefinido: fui.",
            "pl": "Zakończona czynność w konkretnym momencie przeszłości (ayer) wymaga pretérito indefinido: fui.",
            "en": "A completed action at a specific past time (ayer) takes preterite: fui.",
        },
    ),
    DiagnosticQuestion(
        id="q4",
        level="A2",
        prompt={
            "ru": "Выбери конструкцию для планов на завтра:",
            "pl": "Wybierz konstrukcję wyrażającą plany na jutro:",
            "en": "Choose the structure for tomorrow's plans:",
        },
        sentence="Mañana ___ a visitar a mis padres en Valencia.",
        options=("voy", "estoy", "hago"),
        correct=0,
        explanation={
            "ru": "Ближайшие планы выражаются конструкцией ir a + инфинитив: voy a visitar.",
            "pl": "Najbliższe plany wyraża konstrukcja ir a + bezokolicznik: voy a visitar.",
            "en": "Near-future plans use ir a + infinitive: voy a visitar.",
        },
    ),
    DiagnosticQuestion(
        id="q5",
        level="B1",
        prompt={
            "ru": "Выбери верный контраст прошедших времён (фон + событие):",
            "pl": "Wybierz właściwy kontrast czasów przeszłych (tło + nagłe zdarzenie):",
            "en": "Choose the right past-tense contrast (background + sudden event):",
        },
        sentence="Mientras ___ hacia la estación, me llamó Ana.",
        options=("caminaba", "caminé", "camino"),
        correct=0,
        explanation={
            "ru": "Длительный фон после mientras передаётся через pretérito imperfecto: mientras caminaba.",
            "pl": "Tło po mientras wyraża się przez pretérito imperfecto: mientras caminaba.",
            "en": "Ongoing background after mientras takes imperfect: mientras caminaba.",
        },
    ),
    DiagnosticQuestion(
        id="q6",
        level="B1",
        prompt={
            "ru": "Выбери форму глагола после necesito que:",
            "pl": "Wybierz formę czasownika po necesito que:",
            "en": "Choose the verb form after necesito que:",
        },
        sentence="Necesito que ___ el informe antes del jueves.",
        options=("revisas", "revises", "revisaste"),
        correct=1,
        explanation={
            "ru": "После глаголов просьбы/необходимости с другим субъектом (necesito que…) ставится presente de subjuntivo: revises.",
            "pl": "Po necesito que z innym podmiotem używamy presente de subjuntivo: revises.",
            "en": "Necesito que with a different subject triggers present subjunctive: revises.",
        },
    ),
    DiagnosticQuestion(
        id="q7",
        level="B2",
        prompt={
            "ru": "Выбери форму глагола при отрицании мнения (no creo que):",
            "pl": "Wybierz formę czasownika przy zaprzeczeniu opinii (no creo que):",
            "en": "Choose the verb form after negated opinion (no creo que):",
        },
        sentence="No creo que ese titular ___ los datos completos del estudio.",
        options=("refleja", "refleje", "reflejó"),
        correct=1,
        explanation={
            "ru": "Отрицание мнения (no creo que) всегда требует subjuntivo: refleje.",
            "pl": "Zaprzeczenie opinii (no creo que) zawsze wymaga subjuntivo: refleje.",
            "en": "Negated opinion verbs (no creo que) always trigger subjunctive: refleje.",
        },
    ),
    DiagnosticQuestion(
        id="q8",
        level="B2",
        prompt={
            "ru": "Выбери форму для нереального условия в прошлом:",
            "pl": "Wybierz formę dla nierzeczywistego warunku w przeszłości:",
            "en": "Choose the form for a past unreal conditional:",
        },
        sentence="Si hubiéramos previsto el retraso, ___ una partida adicional.",
        options=("reservamos", "habríamos reservado", "reservaremos"),
        correct=1,
        explanation={
            "ru": "Нереальное условие в прошлом сочетает si + pluscuamperfecto de subjuntivo и condicional compuesto: habríamos reservado.",
            "pl": "Warunek nierzeczywisty w przeszłości łączy si + pluscuamperfecto de subjuntivo z condicional compuesto: habríamos reservado.",
            "en": "Past unreal conditionals pair si + pluperfect subjunctive with conditional perfect: habríamos reservado.",
        },
    ),
)


COPY = {
    "ru": {
        "title": "Диагностика испанского",
        "eyebrow": "ES · A1–B2",
        "lead": "8 вопросов с вариантами ответа: слова и грамматика.",
        "submit": "Определить уровень",
        "retry": "Пройти ещё раз",
        "result_title": "Рекомендуемый уровень: {level}",
        "score_line": "Верных ответов: {score} из {total}",
        "open_level": "Открыть уровень {level}",
        "disclaimer": "Это ориентир для выбора уроков, не сертификат CEFR. Устную речь, аудирование и письмо тест не проверяет.",
        "missing": "Остались вопросы без ответа.",
        "correct_label": "Верно",
        "wrong_label": "Правильный ответ:",
        "review_answers": "Разбор ответов",
        "jump_missing": "К первому пропущенному вопросу",
        "back": "К урокам испанского",
    },
    "pl": {
        "title": "Diagnostyka hiszpańskiego",
        "eyebrow": "ES · A1–B2",
        "lead": "8 pytań wielokrotnego wyboru: słownictwo i gramatyka.",
        "submit": "Sprawdź poziom",
        "retry": "Rozwiąż ponownie",
        "result_title": "Rekomendowany poziom: {level}",
        "score_line": "Poprawne odpowiedzi: {score} z {total}",
        "open_level": "Otwórz poziom {level}",
        "disclaimer": "To wskazówka do wyboru lekcji, nie certyfikat CEFR. Test nie sprawdza mówienia, rozumienia ze słuchu ani pisania.",
        "missing": "Nie wszystkie pytania mają odpowiedź.",
        "correct_label": "Dobrze",
        "wrong_label": "Poprawna odpowiedź:",
        "review_answers": "Omówienie odpowiedzi",
        "jump_missing": "Przejdź do pierwszego pominiętego pytania",
        "back": "Do lekcji hiszpańskiego",
    },
    "en": {
        "title": "Spanish level check",
        "eyebrow": "ES · A1–B2",
        "lead": "8 multiple-choice questions on vocabulary and grammar.",
        "submit": "Check my level",
        "retry": "Take again",
        "result_title": "Recommended level: {level}",
        "score_line": "Correct answers: {score} of {total}",
        "open_level": "Open level {level}",
        "disclaimer": "Use the result to choose lessons, not as CEFR certification. The test does not assess speaking, listening or writing.",
        "missing": "Some questions are unanswered.",
        "correct_label": "Correct",
        "wrong_label": "Correct answer:",
        "review_answers": "Review answers",
        "jump_missing": "Go to the first unanswered question",
        "back": "Back to Spanish lessons",
    },
}


def evaluate_spanish_diagnostic(answers: dict[str, int]) -> dict:
    """Evaluate 8 answers and return total score, per-level counts, and recommended level."""
    by_level = {"A1": 0, "A2": 0, "B1": 0, "B2": 0}
    total_correct = 0
    details = []
    for q in QUESTIONS:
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
        "total": len(QUESTIONS),
        "by_level": by_level,
        "recommended_level": recommended,
        "details": details,
    }


@never_cache
@require_http_methods(["GET", "POST"])
def spanish_diagnostic(request: HttpRequest) -> HttpResponse:
    from polskiflow.study_mode import active_web_code

    if request.supabase_user is None:
        return redirect("login")
    if active_web_code(request) != "es":
        return redirect("diagnostic")
    lang = interface_language()
    copy = COPY.get(lang, COPY["ru"])

    selected: dict[str, int] = {}
    result = None
    first_missing = None

    if request.method == "POST":
        for q in QUESTIONS:
            raw = request.POST.get(q.id)
            valid = {str(idx): idx for idx in range(len(q.options))}
            if raw in valid:
                selected[q.id] = valid[raw]
        if len(selected) < len(QUESTIONS):
            first_missing = next(q.id for q in QUESTIONS if q.id not in selected)
        else:
            raw_result = evaluate_spanish_diagnostic(selected)
            rec = raw_result["recommended_level"]
            apply_label = {
                "ru": f"Применить уровень {rec}",
                "pl": f"Ustaw poziom {rec}",
                "en": f"Use level {rec}",
            }.get(lang, f"Применить уровень {rec}")
            result = {
                **raw_result,
                "title": copy["result_title"].format(level=rec),
                "score_line": copy["score_line"].format(score=raw_result["score"], total=raw_result["total"]),
                "apply_level_label": apply_label,
                "open_level_label": copy["open_level"].format(level=rec),
                "open_level_url": f"{reverse('learn-hub')}?level={rec}",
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

    questions = [
        {
            "id": q.id,
            "level": q.level,
            "prompt": q.prompt.get(lang, q.prompt["ru"]),
            "sentence": q.sentence,
            "options": list(enumerate(q.options)),
            "selected": selected.get(q.id),
        }
        for q in QUESTIONS
    ]
    return render(
        request,
        "spanish_diagnostic.html",
        {
            "copy": copy,
            "questions": questions,
            "result": result,
            "first_missing": first_missing,
            "back_url": reverse("learn-hub"),
        },
    )
