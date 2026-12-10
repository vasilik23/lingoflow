from django import template

from polskiflow.italian_pilot import italian_pilot_allowed, italian_pilot_copy

register = template.Library()


@register.simple_tag
def italian_pilot_link(user):
    return italian_pilot_copy()["title"] if italian_pilot_allowed(user) else ""
