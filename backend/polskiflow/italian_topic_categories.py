"""Presentation categories for Italian; never change catalogue order or activity IDs."""

_CATEGORIES = (
    ("daily", ("Люди и повседневность", "Ludzie i codzienność", "People and daily life"),
     ("introductions", "daily-routine", "meeting-friends", "work-message", "weekend-weather", "italian-class", "family", "hobbies-music", "a2-past-weekend", "a2-work-schedule")),
    ("food", ("Еда и покупки", "Jedzenie i zakupy", "Food and shopping"),
     ("cafe", "market", "clothes-shop", "restaurant", "supermarket", "a2-restaurant-booking", "a2-shopping-return")),
    ("travel", ("Город и транспорт", "Miasto i transport", "City and transport"),
     ("station", "directions", "hotel", "museum", "city-bus", "airport", "lost-found", "bike-rental", "a2-train-delay", "a2-city-directions", "a2-weekend-trip")),
    ("health", ("Здоровье и уход", "Zdrowie i pielęgnacja", "Health and personal care"),
     ("doctor", "pharmacy", "appointment", "a2-doctor-follow-up")),
    ("services", ("Дом и услуги", "Dom i usługi", "Home and services"),
     ("post-office", "home-repair", "laundromat", "library", "wifi", "bank-card", "a2-apartment-hunting", "a2-tech-support")),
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
