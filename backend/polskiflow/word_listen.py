"""Small listen-and-choose rounds shared by web courses."""
from base64 import b64encode
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from polskiflow.auth_views import require_browser_user
from polskiflow.word_deck_data import COURSE_COLUMNS, DECKS
from polskiflow.word_deck_views import _context, _gloss_column, _url


_LABELS = {
    "ru": ("На слух", "Послушай и выбери значение", "Озвучка слова", "Показать слово",
           "Звук недоступен. Можно прочитать слово.", "Верно", "Не совсем", "Правильное значение",
           "К плану дня", "Слова на слух"),
    "pl": ("Na słuch", "Posłuchaj i wybierz znaczenie", "Nagranie słowa", "Pokaż słowo",
           "Nagranie jest niedostępne. Możesz przeczytać słowo.", "Dobrze", "Nie tym razem",
           "Poprawne znaczenie", "Wróć do planu dnia", "Słowa ze słuchu"),
    "en": ("Listening", "Listen and choose the meaning", "Word audio", "Show the word",
           "Audio is unavailable. You can read the word instead.", "Correct", "Not quite",
           "Correct meaning", "Back to today’s plan", "Vocabulary listening"),
}
_KEYS = ("mode", "prompt", "audio", "transcript", "unavailable", "correct", "incorrect", "meaning",
         "today", "daily")
_AUDIO_DIR = Path(__file__).with_name("word_audio")


def _labels(locale):
    return dict(zip(_KEYS, _LABELS.get(locale, _LABELS["en"]), strict=True))


def _listen_url(course, level, topic, *, pos=1, from_today=False):
    path = reverse("word-listen", args=(course, level, topic))
    query = [f"card={pos}"] if pos != 1 else []
    if from_today:
        query.append("from=today")
    return f"{path}?{'&'.join(query)}" if query else path


def daily_word_training(course, preferred_level=""):
    """Pick a single compact suggestion without changing lesson or review totals."""
    if course not in COURSE_COLUMNS:
        return None
    level = str(preferred_level or "").lower()
    if level not in DECKS:
        level = "b1" if level in {"b2", "c1", "c2"} else "a1"
    topics = tuple(DECKS[level])
    topic = topics[timezone.localdate().toordinal() % len(topics)]
    locale = (get_language() or "ru").split("-", 1)[0]
    index = {"ru": 0, "pl": 1, "en": 2}.get(locale, 2)
    return {
        "label": _labels(locale)["daily"], "level": level.upper(),
        "theme": DECKS[level][topic][0][index],
        "url": _listen_url(course, level, topic, from_today=True),
    }


def _audio(course, level, topic, pos):
    # The short MP3 for this question is part of the private HTML response.
    # No system voices, client scripts, or extra media endpoint are required.
    try:
        with ZipFile(_AUDIO_DIR / f"{course}.zip") as bank:
            mp3 = bank.read(f"{level}/{topic}/{pos}.mp3")
    except (OSError, KeyError, BadZipFile):
        return ""
    return "data:audio/mpeg;base64," + b64encode(mp3).decode("ascii")


def _choices(words, pos, column):
    # Only use meanings from this deck; keep IDs stable through reload/Back.
    # Vary the right answer's position over the round.
    indices = [((pos - 1 + gap) % len(words)) for gap in (3, 6, 8)]
    indices.insert((pos * 3 + pos // 3) % 4, pos - 1)
    return [{"id": str(i + 1), "text": words[i][column]} for i in indices]


@never_cache
@require_safe
@require_browser_user
def word_listen(request, course_id, level, topic):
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
    from_today = request.GET.get("from") == "today"
    labels = _labels(locale)
    context.update(
        listen=labels, deck_title=titles[index], selected_level=level.upper(),
        catalog_url=f"{reverse('word-decks')}?level={level}", position=pos,
        deck_url=_listen_url(course, level, topic, from_today=from_today),
        cards_url=_url(course, level, topic), finished=pos > len(words), total=len(words),
        from_today=from_today,
    )
    if pos <= len(words):
        column = _gloss_column(course, locale)
        choices = _choices(words, pos, column)
        by_id = {choice["id"]: choice["text"] for choice in choices}
        answer = request.GET.get("answer")
        if answer is not None and answer not in by_id:
            raise Http404
        word = words[pos - 1]
        context.update(
            front=word[COURSE_COLUMNS[course]], audio_url=_audio(course, level, topic, pos),
            choices=choices, answered=answer is not None, chosen=by_id.get(answer),
            correct=answer == str(pos), meaning=word[column],
            next_url=_listen_url(course, level, topic, pos=pos + 1, from_today=from_today),
        )
    return render(request, "word_listen.html", context)
