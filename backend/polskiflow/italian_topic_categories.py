"""Presentation categories for Italian; never change catalogue order or activity IDs."""

_CATEGORIES = (
    ("daily", ("Люди и повседневность", "Ludzie i codzienność", "People and daily life"),
     ("introductions", "daily-routine", "meeting-friends", "work-message", "weekend-weather", "italian-class", "family")),
    ("food", ("Еда и покупки", "Jedzenie i zakupy", "Food and shopping"),
     ("cafe", "market", "clothes-shop", "restaurant", "supermarket")),
    ("travel", ("Город и транспорт", "Miasto i transport", "City and transport"),
     ("station", "directions", "hotel", "museum", "city-bus", "airport", "lost-found")),
    ("health", ("Здоровье и уход", "Zdrowie i pielęgnacja", "Health and personal care"),
     ("doctor", "pharmacy", "appointment")),
    ("services", ("Дом и услуги", "Dom i usługi", "Home and services"),
     ("post-office", "home-repair", "laundromat", "library", "wifi")),
)
_OTHER = ("other", ("Другие темы", "Inne tematy", "Other topics"))
_CATEGORY_FOR = {topic: key for key, _, topics in _CATEGORIES for topic in topics}


def italian_topic_categories(visible_topics, locale):
    """Group only what is visible here; uncategorized additions remain discoverable."""
    language = {"ru": 0, "pl": 1, "en": 2}.get(locale, 0)
    by_category = {}
    for topic in visible_topics:
        by_category.setdefault(_CATEGORY_FOR.get(topic["id"], _OTHER[0]), []).append(topic)
    return [
        {"id": key, "title": titles[language], "topics": topics,
         "open": any(topic["open"] for topic in topics)}
        for key, titles, *_ in (*_CATEGORIES, _OTHER)
        if (topics := by_category.get(key))
    ]
