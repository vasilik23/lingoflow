"""Read-only excerpts of published course lessons for public demos."""
from polskiflow.content import _cache_key, _cached
from polskiflow.learning.models import Lesson, Question

DEMO_LESSONS = {'A1': 'grammar', 'A2': 'past-grammar', 'B1': 'b1edu-grammar'}


def load_demo_lesson(level, *, lesson_id=None):
    target_id = lesson_id or DEMO_LESSONS[level]

    def _load():
        lesson = Lesson.objects.filter(
            id=target_id, is_active=True, topic__is_active=True,
            topic__course__is_active=True, topic__course__level=level,
        ).values('id', 'title', 'theory_title', 'theory_sections', 'minutes').first()
        if not lesson or not lesson['theory_sections']:
            return None
        question = Question.objects.filter(lesson_id=lesson['id'], position=0, is_active=True).values(
            'prompt', 'options', 'correct', 'explanation',
        ).first()
        if not question:
            return None
        return {**lesson, 'level': level, 'theory': lesson['theory_sections'][0], 'question': question}

    return _cached(_cache_key('demo_lesson', f'{level}:{target_id}'), _load, cache_empty=False)
