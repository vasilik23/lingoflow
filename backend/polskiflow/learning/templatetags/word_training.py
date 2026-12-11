from django import template

from polskiflow.word_listen import daily_word_training

register = template.Library()
register.simple_tag(daily_word_training)
