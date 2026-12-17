"""One navigation contract for web practice; course-specific targets stay explicit."""
from urllib.parse import urlencode

from django import template
from django.urls import reverse

from polskiflow.word_deck_views import has_word_decks_for_request

register = template.Library()


@register.inclusion_tag("partials/practice_section_nav.html", takes_context=True)
def practice_tabs(context, active, course=""):
    mode = context.get("study_mode") or {}
    code = course or (mode.get("selected") or {}).get("code") or "pl"
    request = context.get("request")
    hub = reverse("practice-hub")
    trainers = hub
    if code == "es":
        filters = {"remember_tab": "1"}
        selected = (context.get("interactive") or {}).get("selected_level")
        if request and request.GET.get("catalog_level"):
            filters["catalog_level"] = selected or "all"
        elif selected:
            filters["interactive_level"] = selected
        trainers = hub + "?" + urlencode({"view": "exercises", **filters})
        reviews = hub + "?" + urlencode({"view": "reviews", **filters})
    elif code == "it-pilot":
        reviews = reverse("italian-phrase-review")
    else:
        reviews = hub + "?view=reviews#daily-review"
    show_words = has_word_decks_for_request(request, code) if request else True
    return {
        "trainers": trainers, "reviews": reviews,
        "show_words": show_words,
        "show_exam": code == "pl", "active": active,
    }
