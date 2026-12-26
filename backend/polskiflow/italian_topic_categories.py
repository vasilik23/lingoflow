"""Presentation categories for Italian; never change catalogue order or activity IDs."""

_CATEGORIES = (
    ("daily", ("Люди и повседневность", "Ludzie i codzienność", "People and daily life"),
     ("introductions", "daily-routine", "meeting-friends", "work-message", "weekend-weather", "italian-class", "family", "hobbies-music", "a2-past-weekend", "a2-work-schedule", "a2-hobbies-weekends", "a2-local-events", "b1-job-interview", "b1-remote-work", "b1-project-deadline", "b1-client-meeting", "b1-quarterly-review", "b1-vendor-negotiation", "b1-course-feedback", "b1-team-onboarding", "b1-project-review", "b2-budget-tradeoff", "b2-data-ethics", "b2-media-sources", "b2-async-work", "b2-public-debate", "b2-media-literacy")),
    ("food", ("Еда и покупки", "Jedzenie i zakupy", "Food and shopping"),
     ("cafe", "market", "clothes-shop", "restaurant", "supermarket", "a2-restaurant-booking", "a2-shopping-return", "a2-family-dinner", "a2-grocery-market", "a2-clothes-sizes")),
    ("travel", ("Город и транспорт", "Miasto i transport", "City and transport"),
     ("station", "directions", "hotel", "museum", "city-bus", "airport", "lost-found", "bike-rental", "a2-train-delay", "a2-city-directions", "a2-weekend-trip", "a2-museum-visit", "a2-car-rental", "b1-travel-claim", "b2-urban-policy", "b2-sustainability", "b2-energy-transition", "b2-energy-efficiency", "b2-supply-chain", "b2-climate-policy", "b2-sustainable-cities")),
    ("health", ("Здоровье и уход", "Zdrowie i pielęgnacja", "Health and personal care"),
     ("doctor", "pharmacy", "appointment", "a2-doctor-follow-up", "a2-pet-care", "b1-medical-visit", "b1-health-habits")),
    ("services", ("Дом и услуги", "Dom i usługi", "Home and services"),
     ("post-office", "home-repair", "laundromat", "library", "wifi", "bank-card", "a2-apartment-hunting", "a2-tech-support", "a2-bank-transfer", "a2-post-package", "b1-rental-contract", "b1-service-ticket", "b1-banking-dispute", "b1-public-services", "b1-software-update", "b2-contract-terms", "b2-consumer-rights", "b2-digital-privacy", "b2-cloud-migration")),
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
