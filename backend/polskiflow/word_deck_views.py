"""Practice words by topic without changing course level or stored progress."""
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from polskiflow.auth_views import require_browser_user
from polskiflow.practice_drills import drill_copy
from polskiflow.progress_store import load_profile_level
from polskiflow.study_mode import active_web_code
from polskiflow.word_deck_data import COURSE_COLUMNS, COURSE_LOCALES, COURSE_NAMES, DECKS, word_audio_data_uri


_COPY = {
    "ru": ("Карточки слов", "Выбери тему. Здесь только слова, без уроков и тестов.",
           "Уровень колоды", "слов", "Показать значение", "Назад", "Следующее слово", "Завершить",
           "Колода пройдена", "Повторить колоду", "К колодам", "К практике", "Карточка", "На слух", "Карточки", "Написать",
           "Темы карточек", "Отдельные упражнения", "Тренировки", "Тема", "Выбери тему выше, чтобы открыть тренировки по ней."),
    "pl": ("Fiszki ze słowami", "Wybierz temat. Tu są tylko słowa, bez lekcji i testów.",
           "Poziom zestawu", "słów", "Pokaż znaczenie", "Wstecz", "Następne słowo", "Zakończ",
           "Zestaw ukończony", "Powtórz zestaw", "Wróć do zestawów", "Wróć do ćwiczeń", "Fiszka", "Na słuch", "Fiszki", "Wpisz",
           "Tematy fiszek", "Dodatkowe ćwiczenia", "Ćwiczenia", "Temat", "Wybierz temat powyżej, aby rozpocząć ćwiczenia."),
    "en": ("Word flashcards", "Choose a topic. Just vocabulary, no lessons or tests.",
           "Deck level", "words", "Show meaning", "Back", "Next word", "Finish",
           "Deck complete", "Repeat deck", "Back to decks", "Back to practice", "Card", "Listening", "Flashcards", "Type it",
           "Topic decks", "Word exercises", "Exercises", "Topic", "Choose a topic above to start training."),
}
_KEYS = ("title", "intro", "level", "words", "reveal", "previous", "next", "finish", "complete",
         "restart", "catalog", "practice", "card", "listening", "flashcards", "type",
         "topics_heading", "drills_heading", "trainings_heading", "topic_label", "choose_topic_hint")


_ITALIAN_SUPPLEMENTAL = {
    "ru": "Это дополнительные слова. Курс итальянского сейчас охватывает уровни A1–B2.",
    "pl": "To dodatkowe słownictwo. Kurs włoskiego obejmuje obecnie poziomy A1–B2.",
    "en": "This is extra vocabulary. The Italian course currently covers levels A1–B2.",
}


_FALLBACK_NOTE = {
    "ru": "Карточки для уровней B2–C2 пока в разработке — показываем слова B1.",
    "pl": "Fiszki dla poziomów B2–C2 są jeszcze w przygotowaniu — pokazujemy słowa B1.",
    "en": "Flashcards for B2–C2 are still in development — showing B1 words.",
}


def _scope_note(course, level, locale):
    if course == "en" and locale == "en":
        return "English course flashcards currently show Russian translations while English definitions are in progress."
    if course == "it-pilot" and level in {"c1", "c2"}:
        return _ITALIAN_SUPPLEMENTAL[locale]
    if level not in DECKS:
        return _FALLBACK_NOTE[locale]
    return ""


def _context(request):
    code = active_web_code(request)
    if code not in COURSE_COLUMNS:
        raise Http404
    locale = (get_language() or "ru").split("-", 1)[0]
    locale = locale if locale in _COPY else "en"
    index = {"ru": 0, "pl": 1, "en": 2}[locale]
    return code, locale, index, {
        "labels": dict(zip(_KEYS, _COPY[locale], strict=True)),
        "course_name": COURSE_NAMES[code][index], "word_language": COURSE_LOCALES[code],
    }


def _url(course, level, topic, step=1):
    path = reverse("word-deck", args=(course, level, topic))
    return f"{path}?card={step}" if step != 1 else path


def _gloss_column(course, locale):
    if course == "en" and locale == "en":
        return 3
    return {"ru": 3, "pl": 5 if course == "pl" else 0, "en": 4}[locale]


def active_deck_level(request, course=""):
    code = course or active_web_code(request)
    if code == "es":
        from polskiflow.spanish_level import spanish_level_preference
        return (spanish_level_preference(request) or "A1").lower()
    if code in {"it-pilot", "en"}:
        from polskiflow.package_level import package_course_level
        return package_course_level(request, code).lower()
    user = getattr(request, "supabase_user", None)
    token = getattr(request, "supabase_access_token", None)
    if user and token:
        saved = load_profile_level(token, user.id)
        if saved:
            return str(saved).strip().lower()
    return "a1"


def has_word_decks_for_request(request, course=""):
    code = course or active_web_code(request)
    return code in COURSE_COLUMNS


@never_cache
@require_safe
@require_browser_user
def word_decks(request):
    course, locale, index, context = _context(request)
    level = active_deck_level(request, course)
    deck_level = level if level in DECKS else "b1"
    level_decks = DECKS[deck_level]
    requested_training = request.GET.get("training", "").strip()
    selected_training = requested_training if requested_training in {"flashcards", "listen", "write"} else ""
    training_label_key = {"flashcards": "flashcards", "listen": "listening", "write": "type"}.get(selected_training, "")
    selected_training_label = context["labels"][training_label_key] if training_label_key else ""

    def _topic_href(topic_slug):
        if selected_training == "flashcards":
            return _url(course, deck_level, topic_slug)
        if selected_training == "listen":
            return reverse("word-listen", args=(course, deck_level, topic_slug))
        if selected_training == "write":
            return f"{reverse('word-listen', args=(course, deck_level, topic_slug))}?mode=write"
        return f"?topic={topic_slug}"

    personal_due_count = 0
    if course == "pl" and not selected_training:
        user = getattr(request, "supabase_user", None)
        token = getattr(request, "supabase_access_token", None)
        if user and token:
            from django.utils import timezone
            from polskiflow.dictionary_store import load_personal_words
            from polskiflow.domain.daily_plan import count_due_words

            personal_words = load_personal_words(token, user.id)
            if personal_words is not None:
                personal_due_count = count_due_words(personal_words, timezone.localdate())

    context.update(
        selected_level=level.upper(), deck_level=deck_level.upper(),
        scope_note=_scope_note(course, level, locale),
        show_word_drills=course in COURSE_COLUMNS,
        drill_copy=drill_copy(),
        personal_due_count=personal_due_count,
        selected_training=selected_training,
        selected_training_label=selected_training_label,
        topics=[
            {
                "slug": topic,
                "title": titles[index],
                "count": len(words),
                "href": _topic_href(topic),
            }
            for topic, (titles, words) in level_decks.items()
        ],
    )
    return render(request, "word_decks.html", context)


@never_cache
@require_safe
@require_browser_user
def word_deck(request, course_id, level, topic):
    course, locale, index, context = _context(request)
    if course_id != course:
        return redirect("word-decks")
    item = DECKS.get(level, {}).get(topic)
    if item is None:
        raise Http404
    titles, words = item
    sizes = {str(i): i for i in range(1, len(words) + 2)}
    pos = sizes.get(request.GET.get("card", "1"))
    if pos is None:
        raise Http404
    topic_keys = tuple(DECKS.get(level, {}))
    next_topic_url = ""
    next_topic_title = ""
    if pos > len(words) and topic in topic_keys:
        next_idx = topic_keys.index(topic) + 1
        if next_idx < len(topic_keys):
            next_slug = topic_keys[next_idx]
            next_topic_url = _url(course, level, next_slug)
            next_topic_title = DECKS[level][next_slug][0][index]
    context.update(
        deck_title=titles[index], selected_level=level.upper(), total=len(words),
        scope_note=_scope_note(course, level, locale),
        audio_url="",
        catalog_url=f"{reverse('word-decks')}?training=flashcards", position=pos,
        deck_url=_url(course, level, topic), finished=pos > len(words),
        next_topic_url=next_topic_url, next_topic_title=next_topic_title,
        listen_url=reverse("word-listen", args=(course, level, topic)),
    )
    if pos > len(words):
        from polskiflow.practice_drills import record_drill_completion
        record_drill_completion(request, course, f"word-deck-{level.lower()}-{topic}")
    if pos <= len(words):
        word = words[pos - 1]
        gloss = _gloss_column(course, locale)
        context.update(
            front=word[COURSE_COLUMNS[course]], back=word[gloss],
            audio_url=word_audio_data_uri(course, level, topic, pos),
            next_url=_url(course, level, topic, pos + 1),
            previous_url=_url(course, level, topic, pos - 1) if pos > 1 else "",
        )
    return render(request, "word_decks.html", context)
