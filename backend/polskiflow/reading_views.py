"""Reading library and personal dictionary browser flows."""

import re
from datetime import timedelta
from functools import partial
from django.core import signing
from urllib.parse import urlencode

from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBadRequest
from django.utils.translation import gettext
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST, require_http_methods

from polskiflow.auth_views import require_browser_user, select_cefr_level
from polskiflow.content import reading_text, reading_texts, task
from polskiflow.course_navigation import origin_label, reading_origin
from polskiflow.dictionary_store import (
    delete_personal_word,
    load_personal_words,
    save_personal_word,
    compare_and_save_personal_word_review,
)
from polskiflow.domain.fsrs import schedule_next
from polskiflow.domain.sm2 import DEFAULT_SM2_STATE, Sm2State, parse_reviewed_at
from polskiflow.domain.daily_plan import count_due_words
from polskiflow.domain.course_rules import POLISH_WEB_RULES
from polskiflow.domain.dictionary_review import is_review_due, is_reviewable_word, read_review, sign_review
from polskiflow.mistake_catalog import reviewable_mistake_prompts
from polskiflow.mistake_store import load_mistakes
from polskiflow.domain.reading_catalog import (
    READING_DURATION_FILTERS,
    filter_reading_texts,
)
from polskiflow.progress_store import load_dashboard_progress, save_lesson_completion
from polskiflow.parallel_reads import parallel_reads
from polskiflow.reading_bookmark_store import load_reading_bookmarks, set_reading_bookmark
from polskiflow.collection_store import load_collection_summaries
from polskiflow.news_feed import CATEGORIES, CATEGORY_IDS, latest_official_news
from polskiflow.domain.reading_glossary_forms import with_reading_forms
from polskiflow.domain.library_audio import audio_url
from polskiflow.domain.topic_journeys import PILOTS
from polskiflow.learning.templatetags.ui import learning_text

REVIEW_QUALITIES = {"again", "hard", "good", "easy"}
PRACTICE_WORD_IDS_SESSION_KEY = "dictionary_practice_word_ids"
PRACTICE_MODE_SESSION_KEY = "dictionary_practice_mode"
PRACTICE_SOURCE_SESSION_KEY = "dictionary_practice_source"
PRACTICE_ORIGIN_SESSION_KEY = "dictionary_practice_origin"
PRACTICE_ANSWER_SESSION_KEY = "dictionary_practice_answer"
PRACTICE_MODES = {"translation", "lemma", "context"}
READING_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
DICTIONARY_QUERY_MAX_LENGTH = 80
DICTIONARY_REVIEW_FILTERS = {"", "due", "upcoming"}


@require_browser_user
def reading_library(request: HttpRequest) -> HttpResponse:
    selected_category = request.GET.get("category", "")
    if selected_category in CATEGORY_IDS:
        return redirect(f"/news/?{urlencode({'category': selected_category})}")
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    token, owner = request.supabase_access_token, request.supabase_user.id
    dashboard, bookmarks = parallel_reads(
        partial(load_dashboard_progress, token, owner, fallback_name),
        partial(load_reading_bookmarks, token, owner),
    )
    selected_level = select_cefr_level(request, dashboard.level)
    texts = reading_texts()
    for text in texts:
        if text.get("level") not in READING_LEVELS:
            text["level"] = "A1"
    level_texts = [text for text in texts if text["level"] == selected_level]
    topic_options = sorted(
        {
            (text["topic_id"], text["topic_title"])
            for text in level_texts
            if text.get("topic_id")
        },
        key=lambda item: item[1].casefold(),
    )
    filters = _catalog_filters(request.GET, {item[0] for item in topic_options})
    saved_only = filters["saved"] == "1"
    filtered_texts = filter_reading_texts(
        level_texts,
        query=filters["q"],
        topic_id=filters["topic"],
        duration=filters["duration"],
    )
    for text in filtered_texts:
        text["saved"] = text["id"] in (bookmarks or set())
    if saved_only:
        filtered_texts = [text for text in filtered_texts if text["saved"]]
    from_practice = request.GET.get("from") == "practice"
    preserved_filters = {key: value for key, value in filters.items() if value}
    catalog_params = {"level": selected_level, **preserved_filters}
    if from_practice:
        catalog_params["from"] = "practice"
    catalog_query = urlencode(catalog_params)
    for text in filtered_texts:
        text["href"] = f'{reverse("reader", args=[text["id"]])}?{catalog_query}'
    return render(
        request,
        "reading/library.html",
        {
            "texts": filtered_texts,
            "selected_reading_level": selected_level,
            "selected_level": selected_level,
            "reading_levels": READING_LEVELS,
            "reading_filters": filters,
            "reading_topic_options": topic_options,
            "reading_result_count": len(filtered_texts),
            "reading_filters_active": bool(preserved_filters),
            "reading_filter_count": len(preserved_filters),
            "saved_only": saved_only,
            "bookmarks_available": bookmarks is not None,
            "from_practice": from_practice,
            "navigation_section_override": "practice" if from_practice else "learn",
        },
    )


def _catalog_filters(params, topic_ids):
    topic = params.get("topic", "")
    duration = params.get("duration", "")
    return {
        "q": params.get("q", "").strip()[:120],
        "topic": topic if topic in topic_ids else "",
        "duration": duration if duration in READING_DURATION_FILTERS else "",
        "saved": "1" if params.get("saved") == "1" else "",
    }


def _reader_catalog_query(params, text):
    # A catalog-origin link always names the same level as the linked text.
    # Known filter values only; never use a supplied URL as navigation context.
    level = text.level if text.level in READING_LEVELS else "A1"
    if params.get("level") != level:
        return ""
    filters = _catalog_filters(params, {text.topic_id} if text.topic_id else set())
    return urlencode({"level": level, **{key: value for key, value in filters.items() if value}})


@require_browser_user
def news_library(request: HttpRequest) -> HttpResponse:
    selected_category = request.GET.get("category", "")
    if selected_category not in CATEGORY_IDS:
        selected_category = ""
    categories = [
        {
            **category,
            "href": f"?{urlencode({'category': category['id']})}#news-title",
        }
        for category in CATEGORIES
    ]
    return render(
        request,
        "reading/news.html",
        {
            "news_all_href": "?#news-title",
            "news": latest_official_news(category=selected_category or None),
            "news_categories": categories,
            "selected_news_category": selected_category,
        },
    )


def _polish_topic_origin(params, text):
    def resolve(origin):
        pilot = PILOTS.get(origin.item_id)
        if (
            origin.kind == "topic" and not origin.variant and pilot
            and origin.item_id == text.topic_id and pilot["reading_id"] == text.id
        ):
            return reverse("topic-journey", args=[origin.item_id])
        return None

    return reading_origin(params, resolve)


def _reader_query(params, text, origin=None):
    catalog_query = _reader_catalog_query(params, text)
    origin_query = urlencode(origin.params()) if origin else ""
    return "&".join(part for part in (catalog_query, origin_query) if part)


@require_browser_user
def reader(request: HttpRequest, text_id: str) -> HttpResponse:
    text = reading_text(text_id)
    if text is None:
        raise Http404
    pilot_id = next((key for key, value in PILOTS.items() if value['reading_id'] == text.id and key == text.topic_id), None)
    catalog_query = _reader_catalog_query(request.GET, text)
    origin, origin_url = _polish_topic_origin(request.GET, text)
    reader_query = _reader_query(request.GET, text, origin)
    level = text.level if text.level in READING_LEVELS else "A1"
    reading_back_href = (
        f"{reverse('reading-library')}?{catalog_query or urlencode({'level': level})}#texts-title"
    )
    metadata = text.source_metadata if isinstance(text.source_metadata, dict) else {}
    raw_self_check = metadata.get("self_check")
    reading_self_check = [
        item for item in raw_self_check[:5]
        if isinstance(item, dict)
        and all(isinstance(item.get(key), str) and item[key].strip() for key in ("question", "answer"))
    ] if isinstance(raw_self_check, list) else []
    comprehension_lesson_id = metadata.get("comprehension_lesson_id", "")
    comprehension_task = (
        task(comprehension_lesson_id)
        if isinstance(comprehension_lesson_id, str) and comprehension_lesson_id
        else None
    )
    token, owner = request.supabase_access_token, request.supabase_user.id
    bookmarks, collections = parallel_reads(
        partial(load_reading_bookmarks, token, owner),
        partial(load_collection_summaries, token, owner),
    )
    paragraphs = _tokenize(text.paragraphs, text.glossary, text.id)
    matched_words = {token.get("glossary_word", token["word"]) for paragraph in paragraphs for token in paragraph if token.get("translation")}
    glossary_words = [
        {"text": surface, "word": surface, **entry}
        for surface, entry in _glossary_entries(text.glossary).items()
        if surface not in matched_words
    ]
    return render(
        request,
        "reading/reader.html",
        {
            "text": text,
            "reading_back_href": origin_url or (
                reverse("topic-journey", args=[pilot_id]) if pilot_id and not catalog_query else reading_back_href
            ),
            "reading_back_label": origin_label(origin.kind) if origin else gettext("Назад"),
            "reader_context": f"?{reader_query}" if reader_query else "",
            "reader_return_href": f"{reverse('reader', args=[text_id])}?{reader_query}" if reader_query else "",
            "reading_audio_url": audio_url(f'reading-{text.id}', ' '.join(text.paragraphs)),
            "paragraphs": paragraphs,
            "glossary_words": glossary_words,
            "has_inline_glossary": bool(matched_words),
            "comprehension_task": comprehension_task,
            "reading_self_check": reading_self_check,
            "is_bookmarked": text_id in (bookmarks or set()),
            "bookmarks_available": bookmarks is not None,
            "collection_choices": collections or [],
            "collections_available": collections is not None,
        },
    )


@require_POST
@require_browser_user
def toggle_reading_bookmark(request: HttpRequest, text_id: str) -> HttpResponse:
    if reading_text(text_id) is None:
        raise Http404
    saved = request.POST.get("saved") == "1"
    set_reading_bookmark(request.supabase_access_token, request.supabase_user.id, text_id, saved)
    candidate = request.POST.get("next", "")
    if candidate and url_has_allowed_host_and_scheme(candidate, {request.get_host()}, require_https=request.is_secure()):
        return redirect(candidate)
    return redirect("reader", text_id=text_id)


_NON_POLISH_WORD_PREFIXES = ("es:", "en:", "it-pilot:")


def _course_personal_words(words: list[dict] | None, course_code: str) -> list[dict]:
    if not words:
        return []
    if course_code == "pl":
        return [
            w for w in words
            if not str(w.get("source_text_id") or "").startswith(_NON_POLISH_WORD_PREFIXES)
        ]
    prefix = f"{course_code}:"
    return [w for w in words if str(w.get("source_text_id") or "").startswith(prefix)]


def _reading_library_url_for_course(course_code: str) -> str:
    if course_code == "es":
        return reverse("spanish-reading-library")
    if course_code == "en":
        return reverse("english-reading")
    if course_code == "it-pilot":
        return reverse("italian-pilot-reading")
    return reverse("reading-library")


@require_browser_user
@require_http_methods(["GET", "HEAD", "POST"])
def dictionary(request: HttpRequest) -> HttpResponse:
    from polskiflow.study_mode import active_web_code

    course_code = active_web_code(request)
    if request.method == "POST":
        word = request.POST.get("word", "").strip()[:120]
        translation = request.POST.get("translation", "").strip()[:180]
        context = request.POST.get("context", "").strip()[:500]
        if word and translation:
            source_id = "manual" if course_code == "pl" else f"{course_code}:manual"
            save_personal_word(
                request.supabase_access_token,
                request.supabase_user.id,
                word,
                translation,
                context,
                source_id,
            )
        next_url = request.POST.get("next", "").strip()
        if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
            return redirect(next_url)
        return redirect("dictionary")

    words = load_personal_words(
        request.supabase_access_token, request.supabase_user.id
    )
    scoped_words = _course_personal_words(words, course_code)
    # Search the same presentation label that is rendered, while retaining the
    # canonical stored translation for export, grading and language changes.
    all_words = [
        {**word, "display_translation": learning_text(word.get("translation", ""))}
        for word in scoped_words
    ]
    query = request.GET.get("q", "").strip()[:DICTIONARY_QUERY_MAX_LENGTH]
    review_filter = request.GET.get("review", "")
    if review_filter not in DICTIONARY_REVIEW_FILTERS:
        review_filter = ""
    filtered_words = _filter_dictionary_words(
        all_words, query=query, review_filter=review_filter
    )
    due_count = count_due_words(all_words, timezone.localdate())
    return render(
        request,
        "reading/dictionary.html",
        {
            "words": filtered_words,
            "available": words is not None,
            "can_practice": due_count > 0,
            "due_count": due_count,
            "mastered_count": max(len(all_words) - due_count, 0),
            "word_count": len(all_words),
            "result_count": len(filtered_words),
            "dictionary_query": query,
            "review_filter": review_filter,
            "filters_active": bool(query or review_filter),
            "word_lang": "it" if course_code == "it-pilot" else course_code,
            "reading_library_url": _reading_library_url_for_course(course_code),
        },
    )


@require_browser_user
def dictionary_practice(request: HttpRequest) -> HttpResponse:
    from polskiflow.study_mode import active_web_code

    course_code = active_web_code(request)
    words = load_personal_words(
        request.supabase_access_token, request.supabase_user.id
    )
    scoped_words = _course_personal_words(words, course_code)
    free_practice = request.GET.get("free") == "1"
    source_text_id = request.GET.get("source", "").strip()
    if source_text_id and reading_text(source_text_id) is None:
        raise Http404
    mode = request.GET.get("mode", "")
    if mode not in PRACTICE_MODES:
        mode = "lemma" if source_text_id else "translation"
    questions = _practice_questions(
        scoped_words, source_text_id=source_text_id or None, mode=mode, free_practice=free_practice
    )
    request.session[PRACTICE_WORD_IDS_SESSION_KEY] = [
        question["id"] for question in questions
    ]
    request.session[PRACTICE_MODE_SESSION_KEY] = mode
    request.session[PRACTICE_SOURCE_SESSION_KEY] = source_text_id
    origin = request.GET.get("from", "")
    if origin not in ("today", "practice", "words") or source_text_id:
        origin = ""
    request.session[PRACTICE_ORIGIN_SESSION_KEY] = origin
    request.session.pop(PRACTICE_ANSWER_SESSION_KEY, None)
    source_word_count = sum(
        1 for word in (words or [])
        if is_reviewable_word(word) and (not source_text_id or word.get("source_text_id") == source_text_id)
    )
    initial = {"question": questions[0], "index": 0, "score": 0} if questions else None
    review_state = sign_review(request.supabase_user.id, initial, mode, source_text_id) if initial else ""
    response = render(
        request,
        "reading/practice.html",
        {
            "available": words is not None,
            "review_state": review_state,
            "word_count": len(words or []),
            "source_text_id": source_text_id,
            "source_word_count": source_word_count,
            "mode": mode,
            **_practice_navigation(source_text_id, mode, origin),
            "question": questions[0] if questions else None,
            "total": len(questions),
            "index": 0,
            "score": 0,
            "selected": None,
        },
    )
    response["Cache-Control"] = "private, no-store"
    return response


@require_POST
@require_browser_user
def dictionary_practice_step(request: HttpRequest) -> HttpResponse:
    words = load_personal_words(
        request.supabase_access_token, request.supabase_user.id
    )
    session_word_ids = request.session.get(PRACTICE_WORD_IDS_SESSION_KEY)
    mode = request.session.get(PRACTICE_MODE_SESSION_KEY, "translation")
    if mode not in PRACTICE_MODES:
        mode = "translation"
    source_text_id = request.session.get(PRACTICE_SOURCE_SESSION_KEY, "")
    if not isinstance(source_text_id, str):
        source_text_id = ""
    origin = request.session.get(PRACTICE_ORIGIN_SESSION_KEY, "")
    navigation = _practice_navigation(source_text_id, mode, origin)
    if words is None:
        return _render_practice_step(request, 'reading/_practice_unavailable.html',
            {'practice_unavailable': True}, mode, source_text_id, navigation)
    questions = _practice_questions(
        words or [],
        word_ids=session_word_ids if isinstance(session_word_ids, list) else None,
        mode=mode,
    )
    try:
        index = int(request.POST.get("index", "0"))
        score = int(request.POST.get("score", "0"))
    except ValueError:
        return HttpResponseBadRequest(gettext("Некорректное состояние тренировки"))
    if not questions or not 0 <= index < len(questions) or not 0 <= score <= index:
        return HttpResponseBadRequest(gettext("Некорректное состояние тренировки"))
    action = request.POST.get("action", "")
    question = questions[index]
    try:
        snapshot = read_review(request.POST.get('review_state', ''), request.supabase_user.id,
            question, index, score, mode, source_text_id, action == 'next')
    except (signing.BadSignature, ValueError, TypeError):
        return _render_practice_step(request, 'reading/_practice_unavailable.html',
            {'practice_unavailable': True, 'practice_expired': True}, mode, source_text_id, navigation)
    # Keep the snapshot from the displayed form, even if a concurrent review finished.
    question = {**question, 'last_reviewed_at': snapshot['reviewed_at']}
    questions[index] = question
    if action == "reveal" and question["recall"]:
        context = _practice_context(questions, index, score, None, answered=True)
    elif action == "answer" and not question["recall"]:
        if mode == "context":
            submitted_answer = request.POST.get("answer", "")
            if not submitted_answer.strip():
                return HttpResponseBadRequest(gettext("Введите слово по-польски"))
            answer_correct = POLISH_WEB_RULES.accepts_text(submitted_answer, question["correct_answer"])
            request.session[PRACTICE_ANSWER_SESSION_KEY] = {
                "index": index,
                "word_id": question["id"],
                "correct": answer_correct,
            }
            context = _practice_context(
                questions,
                index,
                score,
                None,
                answered=True,
                answer_correct=answer_correct,
                submitted_answer=submitted_answer.strip(),
            )
        else:
            try:
                selected = int(request.POST["choice"])
            except (KeyError, ValueError):
                return HttpResponseBadRequest(gettext("Выберите ответ"))
            if not 0 <= selected < len(question["options"]):
                return HttpResponseBadRequest(gettext("Некорректный ответ"))
            context = _practice_context(
                questions, index, score, selected, answered=True
            )
    elif action == "next":
        answer_correct = snapshot['correct']
        selected = snapshot['selected']
        quality = request.POST.get("quality", "")
        if quality not in REVIEW_QUALITIES:
            return HttpResponseBadRequest(gettext("Оцените, насколько легко вспомнилось слово"))
        if question["recall"]:
            # No automatically graded answer exists. A signed reveal is
            # required before the learner can submit their own assessment.
            answer_correct = quality != "again"
        elif not answer_correct:
            quality = "again"
        now = timezone.now()
        state = Sm2State(
            ease_factor=float(question.get("ease_factor", 2.5)),
            interval_days=int(question.get("interval_days", 0)),
            repetitions=int(question.get("repetitions", 0)),
        )
        try:
            previous = parse_reviewed_at(snapshot['reviewed_at'])
            review = schedule_next(state, quality, now.date(), last_review=previous.date() if previous else None)
            reviewed_at = max(now, previous + timedelta(microseconds=1)) if previous else now
            outcome = compare_and_save_personal_word_review(
                request.supabase_access_token, request.supabase_user.id, question['id'],
                review, reviewed_at.isoformat(), snapshot['reviewed_at'])
        except (ValueError, TypeError, OverflowError):
            outcome = 'unavailable'
        if outcome != 'saved':
            context = _practice_context(questions, index, score, selected, answered=True,
                answer_correct=answer_correct, submitted_answer=snapshot['answer'])
            context.update(review_saved=False, review_stale=outcome == 'stale',
                review_state=request.POST['review_state'])
            return _render_practice_step(request, 'reading/_practice_question.html', context, mode, source_text_id, navigation)
        review_saved = True
        request.session.pop(PRACTICE_ANSWER_SESSION_KEY, None)
        next_score = score + answer_correct
        if index + 1 >= len(questions):
            saved = save_lesson_completion(
                request.supabase_access_token,
                request.supabase_user.id,
                "dictionary-practice",
                len(questions),
                next_score,
            )
            if saved:
                request.session.pop(PRACTICE_WORD_IDS_SESSION_KEY, None)
                request.session.pop(PRACTICE_MODE_SESSION_KEY, None)
                request.session.pop(PRACTICE_SOURCE_SESSION_KEY, None)
                request.session.pop(PRACTICE_ORIGIN_SESSION_KEY, None)
                request.session.pop(PRACTICE_ANSWER_SESSION_KEY, None)
            batch_ids = {item["id"] for item in questions}
            today = timezone.localdate(now)
            more_due = any(
                is_reviewable_word(word) and str(word["id"]) not in batch_ids
                and (not source_text_id or word.get("source_text_id") == source_text_id)
                and is_review_due(word.get("next_review_date"), today)
                for word in words
            )
            mistake_review_url = ""
            if not more_due and not source_text_id and origin in ("today", "practice", "words"):
                mistake_rows = load_mistakes(request.supabase_access_token, request.supabase_user.id)
                if reviewable_mistake_prompts(mistake_rows):
                    mistake_review_url = reverse("mistake-practice") + "?" + urlencode({"from": origin})
            return _render_practice_step(
                request,
                "reading/_practice_complete.html",
                {
                    "score": next_score,
                    "total": len(questions),
                    "saved": saved,
                    "review_saved": review_saved,
                    "more_due": more_due,
                    "mistake_review_url": mistake_review_url,
                    "practice_complete": True,
                },
                mode,
                source_text_id,
                navigation,
            )
        context = _practice_context(questions, index + 1, next_score, None)
        context["review_saved"] = review_saved
    else:
        return HttpResponseBadRequest(gettext("Неизвестное действие"))
    return _render_practice_step(
        request,
        "reading/_practice_question.html",
        context,
        mode,
        source_text_id,
        navigation,
    )


def _render_practice_step(request, partial_template, context, mode, source_text_id, navigation):
    context = {**context, **navigation}
    if context.get('question'):
        context.setdefault('review_state', sign_review(request.supabase_user.id, context, mode, source_text_id))
    if request.headers.get("HX-Request") == "true":
        response = render(request, partial_template, context)
        response["Cache-Control"] = "private, no-store"
        return response
    page_context = {
        **context,
        "mode": mode,
        "source_text_id": source_text_id,
    }
    response = render(request, "reading/practice_step_page.html", page_context)
    response["Cache-Control"] = "private, no-store"
    return response


@require_POST
@require_browser_user
def add_dictionary_word(request: HttpRequest, text_id: str) -> HttpResponse:
    text = reading_text(text_id)
    if text is None:
        raise Http404
    surface_word = request.POST.get("word", "").strip().casefold()
    translation = request.POST.get("translation", "").strip()
    context = request.POST.get("context", "").strip()
    entry = with_reading_forms(_glossary_entries(text.glossary), text.id).get(surface_word)
    if (
        not entry
        or translation != entry["translation"]
        or len(context) > 500
    ):
        return HttpResponseBadRequest(gettext("Некорректное слово"))
    word = entry["lemma"]
    saved = save_personal_word(
        request.supabase_access_token,
        request.supabase_user.id,
        word,
        translation,
        context,
        text.id,
    )
    if request.headers.get("HX-Request") == "true":
        return render(
            request,
            "reading/_save_status.html",
            {
                "saved": saved,
                "word": word,
                "practice_url": _practice_url(text.id, "lemma"),
            },
        )
    status = "saved" if saved else "error"
    origin, _ = _polish_topic_origin(request.GET, text)
    reader_query = _reader_query(request.GET, text, origin)
    query = f"{reader_query}&" if reader_query else ""
    return redirect(f"{reverse('reader', args=[text.id])}?{query}word={status}#dictionary-status")


@require_POST
@require_browser_user
def remove_dictionary_word(request: HttpRequest, word_id: str) -> HttpResponse:
    deleted = delete_personal_word(
        request.supabase_access_token, request.supabase_user.id, word_id
    )
    if request.headers.get("HX-Request") == "true" and deleted:
        return HttpResponse("")
    return redirect("dictionary")


def _tokenize(paragraphs: list, glossary: dict, text_id: str = "") -> list[list[dict]]:
    entries = with_reading_forms(_glossary_entries(glossary), text_id)
    # Longest phrases win; word/hyphen boundaries prevent matching inside
    # another word. Keep punctuation and original spacing intact.
    surfaces = sorted(entries, key=len, reverse=True)
    pattern = re.compile(
        r"(?<![\w-])(?:" + "|".join(re.escape(surface) for surface in surfaces) + r")(?![\w-])",
        re.IGNORECASE,
    ) if surfaces else None
    result = []
    for paragraph in paragraphs if isinstance(paragraphs, list) else []:
        if not isinstance(paragraph, str):
            continue
        tokens = []
        cursor = 0
        for match in pattern.finditer(paragraph) if pattern else []:
            if match.start() > cursor:
                tokens.append({"text": paragraph[cursor:match.start()]})
            token = match.group()
            tokens.append({"text": token, "word": token.casefold(), **entries[token.casefold()]})
            cursor = match.end()
        if cursor < len(paragraph):
            tokens.append({"text": paragraph[cursor:]})
        result.append(tokens)
    return result


def _glossary_entries(glossary: dict) -> dict[str, dict[str, str]]:
    """Normalize legacy translations and lemma-aware glossary entries."""
    if not isinstance(glossary, dict):
        return {}
    entries = {}
    for surface, value in glossary.items():
        if not isinstance(surface, str) or not surface.strip():
            continue
        if isinstance(value, str):
            translation = value.strip()
            lemma = surface.strip().casefold()
            part_of_speech = ""
        elif isinstance(value, dict):
            translation = value.get("translation", "")
            lemma = value.get("lemma", surface)
            part_of_speech = value.get("part_of_speech", "")
            if not all(isinstance(item, str) for item in (translation, lemma, part_of_speech)):
                continue
            translation = translation.strip()
            lemma = lemma.strip().casefold()
            part_of_speech = part_of_speech.strip()
        else:
            continue
        if translation and lemma:
            entries[surface.strip().casefold()] = {
                "translation": translation,
                "lemma": lemma,
                "part_of_speech": part_of_speech,
            }
    return entries


def _practice_questions(
    words: list[dict],
    limit: int = 10,
    word_ids: list[str] | None = None,
    source_text_id: str | None = None,
    mode: str = "translation",
    free_practice: bool = False,
) -> list[dict]:
    usable = [word for word in words if is_reviewable_word(word)]
    answer_key = "word" if mode in {"lemma", "context"} else "translation"
    answers = list(dict.fromkeys(word[answer_key] for word in usable))
    recall = mode != "context" and len(answers) < 4
    if word_ids is None:
        today = timezone.localdate()
        chosen_words = [
            word
            for word in usable
            if (not source_text_id or word.get("source_text_id") == source_text_id)
            and (free_practice or is_review_due(word.get("next_review_date"), today))
        ]
        chosen_words.sort(key=lambda word: str(word.get("next_review_date") or ""))
    else:
        words_by_id = {str(word.get("id", "")): word for word in usable}
        chosen_words = [words_by_id[word_id] for word_id in word_ids if word_id in words_by_id]
    questions = []
    for index, word in enumerate(chosen_words[:limit]):
        correct_answer = word[answer_key]
        options = []
        correct = None
        context_text = word.get("context") or ""
        context_gap = _context_with_gap(context_text, word["word"])
        if mode != "context" and not recall:
            distractors = [item for item in answers if item != correct_answer][:3]
            if len(distractors) < 3:
                continue
            options = distractors + [correct_answer]
            correct = index % 4
            options[correct], options[-1] = options[-1], options[correct]
        questions.append(
            {
                "id": str(word.get("id", "")),
                "word": word["word"],
                "prompt": (
                    context_gap
                    if mode == "context" and context_gap
                    else word["translation"] if mode in {"lemma", "context"}
                    else word["word"]
                ),
                "instruction": (
                    "Впиши слово вместо пропуска"
                    if mode == "context" and context_gap
                    else "Впиши слово по-польски"
                    if mode == "context"
                    else "Слово по-польски"
                    if recall and mode == "lemma"
                    else "Перевод"
                    if recall
                    else "Выбери слово по-польски"
                    if mode == "lemma"
                    else "Выбери перевод"
                ),
                "context": "" if context_gap and mode == "context" else context_text,
                "context_missing": mode == "context" and not context_gap,
                "typed": mode == "context",
                "recall": recall,
                "options": options,
                "correct": correct,
                "correct_answer": correct_answer,
                "ease_factor": word.get("ease_factor", DEFAULT_SM2_STATE.ease_factor),
                "interval_days": word.get("interval_days", DEFAULT_SM2_STATE.interval_days),
                "repetitions": word.get("repetitions", DEFAULT_SM2_STATE.repetitions),
                "last_reviewed_at": word.get("last_reviewed_at"),
            }
        )
    return questions


def _practice_navigation(source_text_id, mode, origin):
    if source_text_id:
        return_url = reverse("reader", args=[source_text_id])
        return_label = gettext("Вернуться к тексту")
    elif origin == "today":
        return_url = reverse("home")
        return_label = gettext("К плану на сегодня")
    elif origin == "practice":
        return_url = reverse("practice-hub") + "#daily-review"
        return_label = gettext("Практика")
    elif origin == "words":
        return_url = reverse("word-decks")
        return_label = gettext("Слова")
    else:
        return_url = reverse("dictionary")
        return_label = gettext("Вернуться в словарь")
    return {
        "return_url": return_url,
        "return_label": return_label,
        "return_to_source": bool(source_text_id or origin in ("today", "practice", "words")),
        "repeat_url": _practice_url(source_text_id, mode, origin),
        "mode_urls": {
            item: _practice_url(source_text_id, item, origin)
            for item in ("translation", "lemma", "context")
        },
    }


def _practice_url(source_text_id: str, mode: str, origin: str = "") -> str:
    params = {}
    if source_text_id:
        params["source"] = source_text_id
    if mode != "translation" or source_text_id:
        params["mode"] = mode
    if origin in ("today", "practice", "words") and not source_text_id:
        params["from"] = origin
    query = urlencode(params)
    return f"/dictionary/practice/{'?' + query if query else ''}"


def _filter_dictionary_words(
    words: list[dict], *, query: str = "", review_filter: str = ""
) -> list[dict]:
    """Filter only the already owner-scoped dictionary rows loaded by the store."""

    normalized_query = _normalize_typed_answer(query)
    today = timezone.localdate()
    filtered = []
    for word in words:
        if normalized_query:
            searchable = " ".join(
                str(word.get(field) or "")
                for field in ("word", "translation", "display_translation", "context")
            )
            if normalized_query not in _normalize_typed_answer(searchable):
                continue
        due = is_review_due(word.get("next_review_date"), today)
        if review_filter == "due" and not due:
            continue
        if review_filter == "upcoming" and due:
            continue
        filtered.append(word)
    return filtered


def _normalize_typed_answer(value: str) -> str:
    """Normalize presentation differences while preserving Polish letters."""
    return POLISH_WEB_RULES.normalize_text(value)


def _context_with_gap(context: object, lemma: str) -> str:
    if not isinstance(context, str) or not context.strip():
        return ""
    pattern = re.compile(rf"(?<!\w){re.escape(lemma)}(?!\w)", re.IGNORECASE)
    if not pattern.search(context):
        return ""
    return pattern.sub("_____", context.strip())


def _practice_context(
    questions: list[dict],
    index: int,
    score: int,
    selected: int | None,
    *,
    answered: bool = False,
    answer_correct: bool | None = None,
    submitted_answer: str = "",
) -> dict:
    return {
        "question": questions[index],
        "index": index,
        "score": score,
        "selected": selected,
        "answered": answered,
        "answer_correct": answer_correct,
        "submitted_answer": submitted_answer,
        "total": len(questions),
    }
