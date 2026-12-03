"""Guest B1 mini-mission. The learner's free response stays in the browser."""

from urllib.parse import urlencode

from django.core import signing
from django.shortcuts import render
from django.urls import reverse

from polskiflow.public_demo_store import load_demo_lesson

COPY = {
    "ru": {
        "title": "Перенести встречу",
        "intro_title": "Польский для жизни в Польше",
        "intro_body": "Попробуй перенести встречу по-польски. Разбери ответ, а затем напиши своё сообщение. Аккаунт не нужен.",
        "situation": "Вы договорились встретиться во вторник, но теперь можете только в среду. Выберите сообщение, которое предлагает новый срок.",
        "retry": "Теперь перенесите встречу с четверга на пятницу.",
        "transfer": "Просмотр квартиры назначен на субботу. Попросите перенести его на понедельник.",
        "rule": "В конструкции przełożyć spotkanie na за предлогом na указываем новый день. Старый день можно назвать после z.",
        "correct": "Верно: так вы предлагаете новый день.",
        "incorrect": "В этом варианте новый день указан неверно.",
        "check": "Проверить ответ",
        "write": "Напишите коллеге: вы не можете встретиться в понедельник и предлагаете среду.",
        "sample": "Сравнить с образцом",
        "revise": "Улучшить свой ответ",
        "checklist": "Проверьте, ясно ли указаны прежний и новый дни. Сформулируйте перенос как вежливую просьбу.",
        "revision_label": "Вторая версия сообщения",
        "draft_switch_error": "Браузер не смог сохранить черновики для смены языка. Скопируйте текст и очистите поля, чтобы сменить язык.",
        "listen_title": "Послушайте сообщение перед поездкой",
        "listen_question": "Где договорились встретиться?",
        "listen_check": "Показать ответ и расшифровку",
        "listen_answer": "Перед кассой номер три.",
        "listen_distractor": "В кафе на вокзале.",
        "listen_correct": "Верно. Они встретятся перед кассой номер три.",
        "listen_retry": "Послушайте ещё раз и обратите внимание на место встречи.",
        "listen_replay": "Послушать ещё раз",
        "listen_unavailable": "Не удалось воспроизвести запись. Откройте расшифровку ниже, чтобы продолжить.",
    },
    "pl": {
        "title": "Przełóż spotkanie",
        "intro_title": "Polski na co dzień w Polsce",
        "intro_body": "Spróbuj przełożyć spotkanie po polsku. Sprawdź odpowiedź, a potem napisz własną wiadomość. Bez rejestracji.",
        "situation": "Spotkanie jest we wtorek, ale możesz dopiero w środę. Wybierz wiadomość, która proponuje nowy termin.",
        "retry": "Teraz przełóż spotkanie z czwartku na piątek.",
        "transfer": "Oglądanie mieszkania jest umówione na sobotę. Poproś o przełożenie go na poniedziałek.",
        "rule": "Po przyimku na podajemy nowy dzień spotkania, a po z możemy podać poprzedni dzień.",
        "correct": "Dobrze: ta wiadomość proponuje nowy dzień.",
        "incorrect": "W tej odpowiedzi nowy dzień jest podany nieprawidłowo.",
        "check": "Sprawdź odpowiedź",
        "write": "Napisz do kolegi: nie możesz spotkać się w poniedziałek i proponujesz środę.",
        "sample": "Porównaj z przykładem",
        "revise": "Popraw swoją odpowiedź",
        "checklist": "Sprawdź, czy jasno podajesz poprzedni i nowy dzień. Sformułuj zmianę terminu jako uprzejmą prośbę.",
        "revision_label": "Druga wersja wiadomości",
        "draft_switch_error": "Przeglądarka nie mogła zachować szkiców przy zmianie języka. Skopiuj tekst i wyczyść pola, aby zmienić język.",
        "listen_title": "Posłuchaj wiadomości przed podróżą",
        "listen_question": "Gdzie mają się spotkać?",
        "listen_check": "Pokaż odpowiedź i transkrypcję",
        "listen_answer": "Przed kasą numer trzy.",
        "listen_distractor": "W kawiarni na dworcu.",
        "listen_correct": "Dobrze. Spotkają się przed kasą numer trzy.",
        "listen_retry": "Posłuchaj jeszcze raz i zwróć uwagę na miejsce spotkania.",
        "listen_replay": "Posłuchaj jeszcze raz",
        "listen_unavailable": "Nie udało się odtworzyć nagrania. Otwórz transkrypcję poniżej, aby kontynuować.",
    },
    "en": {
        "title": "Reschedule a meeting",
        "intro_title": "Polish for everyday life in Poland",
        "intro_body": "Try rescheduling a meeting in Polish. Check your answer, then write your own message. No account needed.",
        "situation": "You agreed to meet on Tuesday, but now you can only meet on Wednesday. Choose the message proposing the new date.",
        "retry": "Now move a meeting from Thursday to Friday.",
        "transfer": "Your apartment viewing is on Saturday. Ask to move it to Monday.",
        "rule": "In przełożyć spotkanie na, the new day follows na. You can use z to name the original day.",
        "correct": "Correct: this message proposes the new day.",
        "incorrect": "This answer does not give the new day correctly.",
        "check": "Check answer",
        "write": "Write to a colleague: you cannot meet on Monday and propose Wednesday.",
        "sample": "Compare with the example",
        "revise": "Revise your answer",
        "checklist": "Check that the original and new days are clear. Phrase the change as a polite request.",
        "revision_label": "Second version of your message",
        "draft_switch_error": "The browser could not keep your drafts for the language change. Copy your text and clear both fields to switch languages.",
        "listen_title": "Listen to a message about a meeting before a trip",
        "listen_question": "Where are they meeting?",
        "listen_check": "Show the answer and transcript",
        "listen_answer": "In front of ticket counter number three.",
        "listen_distractor": "At the station café.",
        "listen_correct": "Correct. They are meeting in front of ticket counter number three.",
        "listen_retry": "Listen again and focus on the meeting place.",
        "listen_replay": "Listen again",
        "listen_unavailable": "The recording couldn’t play. Open the transcript below to continue.",
    },
}

QUESTIONS = (
    ("Czy możemy przełożyć spotkanie z wtorku na środę?",
     "Czy możemy przełożyć spotkanie ze środy na wtorek?"),
    ("Czy możemy przełożyć spotkanie z piątku na czwartek?",
     "Czy możemy przełożyć spotkanie z czwartku na piątek?"),
    ("Czy możemy przełożyć oglądanie mieszkania z soboty na poniedziałek?",
     "Czy możemy przełożyć oglądanie mieszkania z poniedziałku na sobotę?"),
)
CORRECT_OPTIONS = (0, 1, 0)
RESUME_SALT = "polskiflow.meeting-mission.resume"
RESUME_FEEDBACK = {1: "incorrect", 2: "correct", 3: "correct"}
LISTENING_TRANSCRIPT = (
    "Pociąg odjeżdża o ósmej piętnaście. Spotkajmy się o ósmej przed kasą numer trzy."
)


def meeting_mission_copy(request):
    return COPY.get(getattr(request, "LANGUAGE_CODE", "ru"), COPY["ru"])


def meeting_mission(request):
    copy = meeting_mission_copy(request)
    step = 0
    status = 200
    if request.method == "POST":
        steps, answers = request.POST.getlist("step"), request.POST.getlist("answer")
        if steps in (["0"], ["1"], ["2"]) and answers in (["0"], ["1"]):
            attempted = int(steps[0])
            passed = int(answers[0]) == CORRECT_OPTIONS[attempted]
            if passed:
                step = 3 if attempted == 2 else 2
            else:
                step = 1
        else:
            status = 400
    elif (token := request.GET.get("resume")):
        try:
            resumed = signing.loads(token, salt=RESUME_SALT)
        except signing.BadSignature:
            resumed = None
        if type(resumed) is int and resumed in RESUME_FEEDBACK:
            step = resumed

    language_next = None
    if step:
        query = urlencode({
            "level": "B1", "mission": "meeting",
            "resume": signing.dumps(step, salt=RESUME_SALT),
        })
        language_next = reverse("public-demo") + "?" + query
    return render(request, "public_mission.html", {
        "mission": copy, "step": step, "feedback": copy.get(RESUME_FEEDBACK.get(step)),
        "language_next": language_next, "hold_language_controls": step == 3,
        "next_lesson": load_demo_lesson("B1", lesson_id="b1work-grammar") if step == 3 else None,
        "listening_transcript": LISTENING_TRANSCRIPT if step == 3 else None,
        "options": QUESTIONS[step] if step < len(QUESTIONS) else (),
    }, status=status)
