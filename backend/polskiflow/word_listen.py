"""Small listen-and-choose rounds shared by web courses."""
from base64 import b64encode
from hashlib import blake2s
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from django.core import signing
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.word_deck_data import COURSE_COLUMNS, DECKS, word_audio_data_uri
from polskiflow.word_deck_views import _context, _gloss_column, _scope_note, _url
from polskiflow.word_translation import matches_translation, normalise_translation


_LABELS = {
    "ru": ("На слух", "Послушай и выбери значение", "Озвучка слова", "Показать слово",
           "Звук недоступен. Можно прочитать слово.", "Верно", "Не совсем", "Правильное значение",
           "К плану дня", "Слова дня", "Тренировка пройдена", "Вся колода"),
    "pl": ("Na słuch", "Posłuchaj i wybierz znaczenie", "Nagranie słowa", "Pokaż słowo",
           "Nagranie jest niedostępne. Możesz przeczytać słowo.", "Dobrze", "Nie tym razem",
           "Poprawne znaczenie", "Wróć do planu dnia", "Słowa dnia", "Ćwiczenie ukończone", "Cały zestaw"),
    "en": ("Listening", "Listen and choose the meaning", "Word audio", "Show the word",
           "Audio is unavailable. You can read the word instead.", "Correct", "Not quite",
           "Correct meaning", "Back to today’s plan", "Words of the day", "Practice complete", "Full deck"),
}
_KEYS = ("mode", "prompt", "audio", "transcript", "unavailable", "correct", "incorrect", "meaning",
         "today", "daily", "round_complete", "full_deck")
_AUDIO_DIR = Path(__file__).with_name("word_audio")
_MAX_ANSWER = 160
_DAILY_SIZE = 5
_WRITING = {
    "ru": ("Послушай и напиши перевод по-русски", "Проверить", "Показать перевод", "Введи перевод.",
           "Совпало", "Сверь свой перевод", "Перевод в колоде", "Твой ответ", "Написать ещё раз"),
    "pl": ("Posłuchaj i wpisz polskie tłumaczenie", "Sprawdź", "Pokaż tłumaczenie", "Wpisz tłumaczenie.",
           "Dobrze", "Porównaj swoje tłumaczenie", "Tłumaczenie z zestawu", "Twoja odpowiedź", "Spróbuj ponownie"),
    "en": ("Listen and type the English translation", "Check", "Show translation", "Enter a translation.",
           "Correct", "Compare your translation", "Deck translation", "Your answer", "Try again"),
}
_WRITING_KEYS = ("prompt", "check", "reveal", "empty", "correct", "compare", "meaning", "submitted", "retry")
_DAILY_SCOPE = {
    "ru": "Подборка меняется каждый день. Этот раунд не меняет очередь повторений.",
    "pl": "Zestaw zmienia się codziennie. Ta runda nie zmienia kolejki powtórek.",
    "en": "This set changes daily. This round does not change your review queue.",
}
_ROUND_COPY = {
    "ru": ("Верных ответов", "Повторить ошибки"),
    "pl": ("Poprawne odpowiedzi", "Powtórz błędy"),
    "en": ("Correct answers", "Retry missed words"),
}


_SELF_CHECK_CONFIRMED = "self-confirmed"
_SELF_CHECK_COPY = {
    "ru": ("Мой перевод подходит", "По твоей оценке", "Совпало автоматически",
           "Другой перевод может подойти. Если смысл тот же, отметь это сам."),
    "pl": ("Moje tłumaczenie pasuje", "Według Twojej oceny", "Dopasowano automatycznie",
           "Inne tłumaczenie może pasować. Jeśli ma to samo znaczenie, zaznacz to samodzielnie."),
    "en": ("My translation fits", "Self-confirmed", "Automatically matched",
           "Another translation may fit. If the meaning is the same, you can mark it yourself."),
}
_SELF_CHECK_KEYS = ("confirm", "count", "auto", "hint")


_DICTATION_COPY = {
    "ru": ("Перевод", "Диктант", "Послушай и запиши слово на изучаемом языке", "Написано верно", "Сверь написание", "Правильное написание"),
    "pl": ("Tłumaczenie", "Dyktando", "Posłuchaj i zapisz usłyszane słowo", "Poprawna pisownia", "Porównaj pisownię", "Poprawna pisownia"),
    "en": ("Translation", "Dictation", "Listen and type what you hear", "Spelling matched", "Compare your spelling", "Correct spelling"),
}
_DICTATION_KEYS = ("tab_translate", "tab_dictation", "prompt", "correct", "compare", "meaning")


def _labels(locale):
    return dict(zip(_KEYS, _LABELS.get(locale, _LABELS["en"]), strict=True))


def _listen_url(course, level, topic, *, pos=1, from_today=False, writing=False, dictation=False, batch=None, round_token=""):
    path = reverse("word-listen", args=(course, level, topic))
    query = [f"card={pos}"] if pos != 1 else []
    if from_today:
        query.append("from=today")
    if batch is not None:
        query.append(f"batch={batch}")
    if dictation:
        query.append("mode=dictation")
    elif writing:
        query.append("mode=write")
    if round_token:
        query.append(f"round={round_token}")
    return f"{path}?{'&'.join(query)}" if query else path


def _daily_batches(total):
    return tuple(range(start, min(start + _DAILY_SIZE, total + 1))
                 for start in range(1, total + 1, _DAILY_SIZE))


def _load_round(token, batch_items, salt):
    """Keep the short round in the link so refreshes and tabs remain independent."""
    try:
        items, results = signing.loads(token, salt=salt, max_age=86400)
    except signing.BadSignature as error:
        raise Http404 from error
    if (not items or items != [item for item in batch_items if item in items]
            or len(results) > len(items)
            or any(type(result) is not bool and result != _SELF_CHECK_CONFIRMED for result in results)):
        raise Http404
    return items, results


def daily_word_training(course, preferred_level=""):
    """Pick a single compact suggestion without changing lesson or review totals."""
    if course not in COURSE_COLUMNS:
        return None
    level = str(preferred_level or "").lower()
    if level and level not in DECKS:
        return None
    if not level:
        level = "a1"
    topics = tuple(DECKS[level])
    turn, topic_index = divmod(timezone.localdate().toordinal(), len(topics))
    topic = topics[topic_index]
    titles, words = DECKS[level][topic]
    batches = _daily_batches(len(words))
    batch = turn % len(batches) + 1
    count = len(batches[batch - 1])
    locale = (get_language() or "ru").split("-", 1)[0]
    index = {"ru": 0, "pl": 1, "en": 2}.get(locale, 2)
    return {
        "label": _labels(locale)["daily"], "level": level.upper(),
        "theme": titles[index],
        "count": {"ru": f"{count} слов", "pl": f"{count} słów", "en": f"{count} words"}.get(locale, f"{count} words"),
        "url": _listen_url(course, level, topic, from_today=True, batch=batch),
    }


def _audio(course, level, topic, pos):
    return word_audio_data_uri(course, level, topic, pos)


def _choice_rank(deck_key, context, candidate):
    return blake2s(f"{deck_key}:{context}:{candidate}".encode(), digest_size=8).digest()


def _choices(words, pos, column, deck_key):
    # Keep the existing option IDs (including links already opened before deploy).
    indices = [((pos - 1 + gap) % len(words)) for gap in (3, 6, 8)]
    indices.sort(key=lambda i: _choice_rank(deck_key, f"card-{pos}", i))
    # Use each correct slot once per four consecutive cards, in a deck-specific order.
    block, step = divmod(pos - 1, 4)
    slots = sorted(range(4), key=lambda i: _choice_rank(deck_key, f"block-{block}", i))
    indices.insert(slots[step], pos - 1)
    return [{"id": str(i + 1), "text": words[i][column]} for i in indices]


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@require_browser_user
def word_listen(request, course_id, level, topic):
    course, locale, index, context = _context(request)
    if course_id != course:
        return redirect("word-decks")
    item = DECKS.get(level, {}).get(topic)
    if item is None:
        raise Http404
    titles, words = item
    context["scope_note"] = _scope_note(course, level, locale)
    from_today = request.GET.get("from") == "today"
    batch_param = request.GET.get("batch")
    batch = None
    item_numbers = range(1, len(words) + 1)
    round_token = request.GET.get("round", "")
    round_results = []
    round_salt = ""
    if batch_param is not None:
        batches = {str(i): (i, rows) for i, rows in enumerate(_daily_batches(len(words)), 1)}
        if not from_today or batch_param not in batches:
            raise Http404
        batch, item_numbers = batches[batch_param]
        round_salt = f"lingoflow.word-round.v1:{request.supabase_user.id}:{course}:{level}:{topic}:{batch}"
        if round_token:
            item_numbers, round_results = _load_round(round_token, item_numbers, round_salt)
    elif round_token:
        raise Http404
    total = len(item_numbers)
    sizes = {str(i): i for i in range(1, total + 2)}
    pos = sizes.get(request.GET.get("card", "1"))
    if pos is None:
        raise Http404
    if round_token and pos != len(round_results) + 1:
        raise Http404
    raw_mode = request.GET.get("mode", "")
    dictation = raw_mode == "dictation"
    writing = raw_mode == "write" or dictation
    if request.method == "POST" and (not writing or pos > total):
        return HttpResponseNotAllowed(["GET", "HEAD"])
    labels = _labels(locale)
    self_check_copy = dict(zip(_SELF_CHECK_KEYS, _SELF_CHECK_COPY[locale], strict=True))
    dictation_copy = dict(zip(_DICTATION_KEYS, _DICTATION_COPY.get(locale, _DICTATION_COPY["en"]), strict=True))
    context.update(
        self_check_copy=self_check_copy,
        dictation=dictation,
        dictation_copy=dictation_copy,
        listen=labels, deck_title=titles[index], selected_level=level.upper(),
        catalog_url=reverse("home") if from_today else f"{reverse('word-decks')}?training={'write' if writing else 'listen'}", position=pos,
        deck_url=_listen_url(course, level, topic, from_today=from_today, writing=writing, dictation=dictation, batch=batch),
        choose_url=_listen_url(course, level, topic, pos=pos, from_today=from_today, batch=batch,
                               round_token=round_token),
        write_url=_listen_url(course, level, topic, pos=pos, from_today=from_today, writing=True, dictation=dictation, batch=batch,
                              round_token=round_token),
        translate_mode_url=_listen_url(course, level, topic, pos=pos, from_today=from_today, writing=True, dictation=False, batch=batch,
                                       round_token=round_token),
        dictation_mode_url=_listen_url(course, level, topic, pos=pos, from_today=from_today, writing=True, dictation=True, batch=batch,
                                       round_token=round_token),
        full_url=_listen_url(course, level, topic, writing=writing, dictation=dictation),
        cards_url=_url(course, level, topic), finished=pos > total, total=total,
        from_today=from_today, batch=batch, round_token=round_token,
        daily_scope=_DAILY_SCOPE[locale] if batch else "",
    )
    if pos > total:
        from polskiflow.practice_drills import record_drill_completion
        record_drill_completion(request, course, f"word-listen-{level.lower()}-{topic}")
    if round_token and pos > total:
        missed = [item for item, result in zip(item_numbers, round_results, strict=True) if result is False]
        score_label, retry_label = _ROUND_COPY[locale]
        self_confirmed = round_results.count(_SELF_CHECK_CONFIRMED)
        context.update(
            round_score=round_results.count(True), round_self_confirmed=self_confirmed,
            round_score_label=self_check_copy["auto"] if self_confirmed else score_label,
            round_retry_label=retry_label,
        )
        if missed:
            retry_token = signing.dumps([missed, []], salt=round_salt)
            context["round_retry_url"] = _listen_url(course, level, topic, from_today=True, writing=writing,
                                                     dictation=dictation, batch=batch, round_token=retry_token)
    if pos <= total:
        item_number = item_numbers[pos - 1]
        word = words[item_number - 1]
        context.update(
            front=word[COURSE_COLUMNS[course]], audio_url=_audio(course, level, topic, item_number),
            next_url=_listen_url(course, level, topic, pos=pos + 1, from_today=from_today, writing=writing, dictation=dictation, batch=batch),
        )
        if writing:
            write_labels = dict(zip(_WRITING_KEYS, _WRITING[locale], strict=True))
            if dictation:
                answer_language = "it" if course == "it-pilot" else course
                expected_value = word[COURSE_COLUMNS[course]]
                write_labels.update(
                    prompt=dictation_copy["prompt"],
                    correct=dictation_copy["correct"],
                    compare=dictation_copy["compare"],
                    meaning=dictation_copy["meaning"],
                )
            else:
                # Name the translation language explicitly when course and UI language match.
                if course == locale == "pl":
                    answer_language = "en"
                elif course == locale == "en":
                    answer_language = "ru"
                else:
                    answer_language = locale
                column = _gloss_column(course, answer_language)
                expected_value = word[column]
                if course == locale == "pl":
                    write_labels["prompt"] = "Posłuchaj i wpisz angielskie tłumaczenie"
                elif course == locale == "en":
                    write_labels["prompt"] = "Listen and type the Russian translation"
            raw = request.POST.get("translation", "")
            typed = raw.strip()[:_MAX_ANSWER]
            submitted = request.method == "POST"
            revealed = submitted and request.POST.get("intent") == "reveal"
            has_answer = (len(raw) <= _MAX_ANSWER and bool(normalise_translation(typed, answer_language)))
            context.update(
                writing_labels=write_labels, write_max=_MAX_ANSWER, typed=typed, answer_language=answer_language,
                answered=submitted and (revealed or has_answer), write_error=submitted and not (revealed or has_answer),
                correct=submitted and not revealed and has_answer and matches_translation(typed, expected_value, answer_language),
                revealed=revealed, meaning=expected_value,
            )
        else:
            column = _gloss_column(course, locale)
            choices = _choices(words, item_number, column, f"{course}:{level}:{topic}")
            by_id = {choice["id"]: choice["text"] for choice in choices}
            answer = request.GET.get("answer")
            if answer is not None and answer not in by_id:
                raise Http404
            context.update(choices=choices, answered=answer is not None, chosen=by_id.get(answer),
                           correct=answer == str(item_number), meaning=word[column])
        if batch and context["answered"] and len(round_results) == pos - 1:
            next_token = signing.dumps([list(item_numbers), [*round_results, context["correct"]]], salt=round_salt)
            context["next_url"] = _listen_url(course, level, topic, pos=pos + 1, from_today=True,
                                              writing=writing, dictation=dictation, batch=batch, round_token=next_token)
            if writing and not dictation and not context["revealed"] and not context["correct"]:
                # A learner may accept a semantically equivalent answer without changing the automatic score.
                # The signed URL contains only the result category, never the typed answer.
                self_token = signing.dumps([list(item_numbers), [*round_results, _SELF_CHECK_CONFIRMED]], salt=round_salt)
                context["self_next_url"] = _listen_url(course, level, topic, pos=pos + 1, from_today=True,
                                                       writing=True, batch=batch, round_token=self_token)
    context["writing"] = writing
    return render(request, "word_listen.html", context)
