"""Small deterministic answer matcher; non-matches are not marked as errors."""
import re
import unicodedata

# Exact concepts only: not fuzzy matches or terms for a different card sense.
_ALIASES = {
    "ru": {
        "ручка": ("шариковая ручка",),
        "рабочая встреча": ("встреча", "совещание"),
        "чек о покупке": ("чек", "кассовый чек"),
        "сдача": ("сдача с покупки",),
        "размер одежды": ("размер",),
        "железнодорожный путь": ("жд путь", "путь"),
        "расписание движения": ("расписание", "расписание транспорта"),
        "рецепт от врача": ("рецепт", "врачебный рецепт", "медицинский рецепт"),
        "лейкопластырь": ("пластырь",),
        "повышенная температура": ("температура", "жар", "лихорадка"),
        "инструкция к лекарству": ("инструкция", "листок-вкладыш"),
        "платежи за коммунальные услуги": ("коммунальные платежи",),
        "обратная связь по работе": ("обратная связь",),
        "электросчётчик": ("счётчик электричества", "счётчик электроэнергии"),
        "арендатор": ("наниматель", "квартиросъёмщик"),
        "крайний срок": ("дедлайн", "срок сдачи"),
        "счёт в кафе": ("счёт",),
        "бутерброд": ("сэндвич",),
        "с собой": ("на вынос",),
        "здесь, в заведении": ("на месте", "здесь"),
        "я бы хотел(а)": ("я бы хотел", "я бы хотела", "мне пожалуйста"),
        "записаться на приём": ("записаться к врачу",),
        "повторный приём": ("контрольный приём", "повторный визит"),
        "расставить приоритеты": ("установить приоритеты",),
    },
    "en": {
        "change (money)": ("change",),
        "return (of goods)": ("return", "returning goods"),
        "tablet (medicine)": ("tablet", "pill"),
        "bill (at a café)": ("bill", "check",),
        "to go": ("takeaway", "takeout",),
        "for here": ("eat in", "dine in",),
        "I’d like": ("I would like",),
        "make an appointment": ("book an appointment",),
        "queue": ("line",),
        "platform": ("train platform", "railway platform"),
        "railway track": ("track", "railroad track"),
        "timetable": ("schedule", "transport schedule"),
        "luggage": ("baggage",),
        "adhesive bandage": ("plaster", "band-aid", "band aid"),
        "medicine leaflet": ("package leaflet", "patient information leaflet"),
        "rental agreement": ("lease", "rental contract"),
        "rent increase": ("rental increase",),
    },
    "pl": {
        "paragon": ("paragon fiskalny",),
        "zniżka": ("rabat",),
        "rozkład jazdy": ("rozkład",),
        "tabletka": ("pigułka",),
        "gorączka": ("podwyższona temperatura",),
        "ulotka": ("ulotka leku", "ulotka do leku"),
        "umowa najmu": ("umowa wynajmu",),
        "licznik prądu": ("licznik energii elektrycznej",),
        "termin wykonania": ("termin realizacji", "deadline"),
    },
}
_WORDS = re.compile(r"[^\W_]+(?:['’][^\W_]+)*", re.UNICODE)


def normalise_translation(value, language):
    value = unicodedata.normalize("NFKC", value).casefold().replace("’", "'")
    if language == "ru":
        value = value.replace("ё", "е")
    words = _WORDS.findall(value)
    if language == "en" and len(words) > 1 and words[0] in {"a", "an", "the", "to"}:
        words = words[1:]
    return " ".join(words)


def matches_translation(answer, expected, language):
    value = normalise_translation(answer, language)
    candidates = (expected, *_ALIASES.get(language, {}).get(expected, ()))
    return bool(value) and any(value == normalise_translation(item, language) for item in candidates)
