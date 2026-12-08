"""RA-05: Adaptive next-step recommendation for Today based on weak recent lessons, mistakes, and due words."""

from django.urls import reverse


WEAK_ACCURACY_THRESHOLD = 0.70
MISTAKE_THRESHOLD = 3
DUE_WORDS_THRESHOLD = 5


def _latest_weak_lesson(recent_completion_results, lesson_map):
    """Find the weakest lesson whose latest recorded attempt scored below 70%."""
    latest_by_lesson = {}
    for row in recent_completion_results or ():
        lesson_id = row.get("lesson_id")
        total = row.get("cards_total") or 0
        known = row.get("cards_known")
        plan_date = row.get("plan_date") or ""
        if not lesson_id or lesson_id not in lesson_map or total <= 0 or known is None:
            continue
        if not lesson_map[lesson_id].get("title"):
            continue
        prev = latest_by_lesson.get(lesson_id)
        if prev is None or plan_date >= prev["plan_date"]:
            latest_by_lesson[lesson_id] = {
                "lesson_id": lesson_id,
                "plan_date": plan_date,
                "accuracy": known / total,
                "percent": round((known / total) * 100),
            }

    weak = [item for item in latest_by_lesson.values() if item["accuracy"] < WEAK_ACCURACY_THRESHOLD]
    if not weak:
        return None
    weak.sort(key=lambda item: (item["accuracy"], item["lesson_id"]))
    chosen = weak[0]
    lesson = lesson_map[chosen["lesson_id"]]
    return {
        "lesson_id": chosen["lesson_id"],
        "title": lesson["title"],
        "percent": chosen["percent"],
    }


def build_adaptive_recommendation(
    *,
    dashboard,
    lesson_map: dict[str, dict],
    mistake_count: int = 0,
    recommended_focus: dict | None = None,
    due_words: int = 0,
    locale: str = "ru",
) -> dict | None:
    """Return a single concise adaptive plan nudge for Today, or None if the learner is on track."""
    if not getattr(dashboard, "available", False):
        return None
    lang = locale if locale in {"ru", "pl", "en"} else "ru"

    weak = _latest_weak_lesson(getattr(dashboard, "recent_completion_results", ()), lesson_map)
    if weak:
        copy = {
            "ru": (
                "Адаптация плана · слабая тема",
                f"В уроке «{weak['title']}» последняя точность — {weak['percent']}%. Короткое повторение закрепит материал.",
                "Повторить урок",
            ),
            "pl": (
                "Adaptacja planu · słabszy temat",
                f"W lekcji „{weak['title']}” ostatni wynik to {weak['percent']}%. Krótka powtórka utrwali materiał.",
                "Powtórz lekcję",
            ),
            "en": (
                "Adaptive plan · weak topic",
                f"Your latest accuracy in “{weak['title']}” was {weak['percent']}%. A quick review will lock it in.",
                "Review lesson",
            ),
        }[lang]
        return {
            "kind": "weak_lesson",
            "badge": copy[0],
            "reason": copy[1],
            "cta": copy[2],
            "url": reverse("lesson", args=[weak["lesson_id"]]),
            "lesson_id": weak["lesson_id"],
            "accuracy_percent": weak["percent"],
        }

    if mistake_count >= MISTAKE_THRESHOLD:
        if recommended_focus:
            focus_title = recommended_focus["title"]
            url = f"{reverse('mistake-practice')}?focus={recommended_focus['id']}&from=today"
            copy = {
                "ru": (
                    "Адаптация плана · ошибки",
                    f"Накопилось {mistake_count} ошибок (фокус: {focus_title}). Разбор сейчас даст быстрый рост.",
                    "Разобрать ошибки",
                ),
                "pl": (
                    "Adaptacja planu · błędy",
                    f"Zebrało się {mistake_count} błędów (obszar: {focus_title}). Szybka powtórka poprawi wynik.",
                    "Popraw błędy",
                ),
                "en": (
                    "Adaptive plan · mistakes",
                    f"You have {mistake_count} mistakes queued (focus: {focus_title}). Fixing them now speeds up progress.",
                    "Review mistakes",
                ),
            }[lang]
        else:
            url = f"{reverse('mistake-practice')}?from=today"
            copy = {
                "ru": (
                    "Адаптация плана · ошибки",
                    f"В тетради накопилось {mistake_count} ошибок. Лучше разобрать их перед новой темой.",
                    "Разобрать ошибки",
                ),
                "pl": (
                    "Adaptacja planu · błędy",
                    f"W zeszycie błędów jest {mistake_count} pozycji. Warto je utrwalić przed nowym tematem.",
                    "Popraw błędy",
                ),
                "en": (
                    "Adaptive plan · mistakes",
                    f"You have {mistake_count} mistakes waiting. Clearing them before a new topic builds retention.",
                    "Review mistakes",
                ),
            }[lang]
        return {
            "kind": "mistakes",
            "badge": copy[0],
            "reason": copy[1],
            "cta": copy[2],
            "url": url,
            "count": mistake_count,
        }

    if due_words >= DUE_WORDS_THRESHOLD:
        copy = {
            "ru": (
                "Адаптация плана · словарь",
                f"К повторению готовы {due_words} слов. Освежи их сейчас, чтобы не потерять интервал.",
                "Повторить слова",
            ),
            "pl": (
                "Adaptacja planu · słownictwo",
                f"Czeka {due_words} słówek do powtórki. Odśwież je teraz, aby utrzymać serię.",
                "Powtórz słówka",
            ),
            "en": (
                "Adaptive plan · vocabulary",
                f"{due_words} words are due for review. Refresh them now to keep your memory interval.",
                "Review words",
            ),
        }[lang]
        return {
            "kind": "due_words",
            "badge": copy[0],
            "reason": copy[1],
            "cta": copy[2],
            "url": f"{reverse('dictionary-practice')}?from=today",
            "count": due_words,
        }

    return None
