"""Original A2 reading with optional self-checks."""
from django.db import migrations


READINGS = ({'id': 'a2-paczka-do-wieczora',
  'topic_id': 'shopping-returns',
  'title': 'Paczka czeka do wieczora',
  'description': 'Марта не успевает забрать посылку из автомата и просит брата помочь.',
  'level': 'A2',
  'minutes': 4,
  'emoji': '📖',
  'paragraphs': ['W piątek rano Marta dostaje wiadomość: paczka już czeka w automacie przy sklepie. Marta może '
                 'ją odebrać tylko do ósmej wieczorem. Zwykle kończy pracę o piątej, ale dziś musi zostać '
                 'dłużej. Dzwoni do brata i pyta: „Czy możesz odebrać moją paczkę po drodze do domu?”.',
                 'Brat ma czas, więc Marta wysyła mu kod odbioru i adres. O wpół do siódmej brat jest już przy '
                 'automacie. Wpisuje kod na ekranie. Otwiera się skrytka. W środku leży małe pudełko. Brat '
                 'zabiera paczkę i pisze do Marty: „Już ją mam!”'],
  'glossary': {'automacie': {'lemma': 'automat', 'translation': 'автомат выдачи посылок'},
               'odebrać': {'lemma': 'odebrać', 'translation': 'забрать, получить'},
               'po drodze': {'lemma': 'po drodze', 'translation': 'по пути'},
               'kod odbioru': {'lemma': 'kod odbioru', 'translation': 'код получения'},
               'o wpół do siódmej': {'lemma': 'o wpół do siódmej', 'translation': 'в половине седьмого'},
               'wpisuje': {'lemma': 'wpisywać', 'translation': 'вводить'},
               'skrytka': {'lemma': 'skrytka', 'translation': 'ячейка'}},
  'source_metadata': {'origin': 'original',
                      'created_for': 'LingoFlow',
                      'self_check': [{'question': 'Do której godziny można odebrać paczkę?',
                                      'answer': 'Do ósmej wieczorem.'},
                                     {'question': 'Dlaczego Marta prosi brata o pomoc?',
                                      'answer': 'Bo musi dłużej zostać w pracy.'}],
                      'comprehension_lesson_id': 'a2-paczka-reading-check'},
  'position': 0,
  'is_active': True},
 {'id': 'a2-swiatlo-na-klatce',
  'topic_id': 'housing-services',
  'title': 'Nie działa światło na klatce',
  'description': 'Павел замечает, что на лестничной площадке не горит свет, и пишет в управляющую компанию.',
  'level': 'A2',
  'minutes': 4,
  'emoji': '📖',
  'paragraphs': ['W poniedziałek wieczorem Paweł wraca do domu. Na drugim piętrze nie działa światło. Naciska '
                 'przycisk przy schodach, ale nadal jest ciemno. W mieszkaniu sprawdza numer telefonu do '
                 'administracji budynku. Jest już późno, więc zamiast dzwonić, pisze wiadomość.',
                 '„Dzień dobry, na drugim piętrze w klatce B nie działa światło. Proszę o sprawdzenie lampy '
                 'przy schodach. Adres: ulica Długa 12. Dziękuję, Paweł”. Następnego dnia rano administracja '
                 'odpisuje, że elektryk przyjdzie po południu. Wieczorem Paweł wraca z pracy. Naciska przycisk '
                 'i tym razem światło się zapala.'],
  'glossary': {'na drugim piętrze': {'lemma': 'na drugim piętrze', 'translation': 'на втором этаже'},
               'nie działa': {'lemma': 'nie działać', 'translation': 'не работать'},
               'naciska': {'lemma': 'naciskać', 'translation': 'нажимать'},
               'administracji budynku': {'lemma': 'administracja budynku',
                                         'translation': 'управляющая компания'},
               'w klatce': {'lemma': 'klatka schodowa', 'translation': 'в подъезде'},
               'odpisuje': {'lemma': 'odpisywać', 'translation': 'отвечать письменно'},
               'się zapala': {'lemma': 'zapalać się', 'translation': 'загораться'}},
  'source_metadata': {'origin': 'original',
                      'created_for': 'LingoFlow',
                      'self_check': [{'question': 'Gdzie dokładnie nie działa światło?',
                                      'answer': 'Na drugim piętrze w klatce B.'},
                                     {'question': 'Kiedy ma przyjść elektryk?',
                                      'answer': 'Następnego dnia po południu.'}],
                      'comprehension_lesson_id': 'a2-swiatlo-reading-check'},
  'position': 1,
  'is_active': True})

LESSONS = ({'id': 'a2-paczka-reading-check',
  'topic_id': 'shopping-returns',
  'title': 'Czy rozumiesz wiadomość o paczce?',
  'plan_title': 'Czy rozumiesz wiadomość o paczce?',
  'kind': 'quiz',
  'subtitle': '5 pytań · A2',
  'description': 'Czy rozumiesz wiadomość o paczce?',
  'minutes': 5,
  'emoji': '📖',
  'theory_title': '',
  'theory_sections': [],
  'source_metadata': {'origin': 'original', 'created_for': 'LingoFlow'},
  'position': 120,
  'is_active': True},
 {'id': 'a2-swiatlo-reading-check',
  'topic_id': 'housing-services',
  'title': 'Czy rozumiesz zgłoszenie o świetle?',
  'plan_title': 'Czy rozumiesz zgłoszenie o świetle?',
  'kind': 'quiz',
  'subtitle': '5 pytań · A2',
  'description': 'Czy rozumiesz zgłoszenie o świetle?',
  'minutes': 5,
  'emoji': '📖',
  'theory_title': '',
  'theory_sections': [],
  'source_metadata': {'origin': 'original', 'created_for': 'LingoFlow'},
  'position': 121,
  'is_active': True})

QUESTIONS = ({'lesson_id': 'a2-paczka-reading-check',
  'prompt': 'Gdzie czeka paczka?',
  'options': ['W automacie przy sklepie', 'W domu Marty', 'Na poczcie'],
  'correct': 0,
  'explanation': 'Wiadomość mówi, że paczka czeka w automacie przy sklepie.',
  'position': 0,
  'is_active': True},
 {'lesson_id': 'a2-paczka-reading-check',
  'prompt': 'Do której godziny można odebrać paczkę?',
  'options': ['Do piątej', 'Do ósmej wieczorem', 'Do północy'],
  'correct': 1,
  'explanation': 'Marta może odebrać paczkę do godziny ósmej wieczorem.',
  'position': 1,
  'is_active': True},
 {'lesson_id': 'a2-paczka-reading-check',
  'prompt': 'Dlaczego Marta prosi brata o pomoc?',
  'options': ['Nie zna adresu', 'Nie ma kodu', 'Musi zostać dłużej w pracy'],
  'correct': 2,
  'explanation': 'Dziś Marta kończy pracę później niż zwykle.',
  'position': 2,
  'is_active': True},
 {'lesson_id': 'a2-paczka-reading-check',
  'prompt': 'Co Marta wysyła bratu?',
  'options': ['Kod odbioru i adres', 'Numer do sklepu', 'Zdjęcie pudełka'],
  'correct': 0,
  'explanation': 'Brat dostaje kod odbioru oraz adres automatu.',
  'position': 3,
  'is_active': True},
 {'lesson_id': 'a2-paczka-reading-check',
  'prompt': 'O której brat jest przy automacie?',
  'options': ['O siódmej', 'O wpół do siódmej', 'O ósmej'],
  'correct': 1,
  'explanation': 'O wpół do siódmej to 18:30 w tej historii.',
  'position': 4,
  'is_active': True},
 {'lesson_id': 'a2-swiatlo-reading-check',
  'prompt': 'Co nie działa?',
  'options': ['Domofon', 'Światło przy schodach', 'Pralka'],
  'correct': 1,
  'explanation': 'Paweł naciska przycisk, ale nadal jest ciemno.',
  'position': 0,
  'is_active': True},
 {'lesson_id': 'a2-swiatlo-reading-check',
  'prompt': 'Gdzie dokładnie jest problem?',
  'options': ['Na parterze w klatce A', 'Na pierwszym piętrze w klatce B', 'Na drugim piętrze w klatce B'],
  'correct': 2,
  'explanation': 'Paweł podaje piętro i klatkę w wiadomości.',
  'position': 1,
  'is_active': True},
 {'lesson_id': 'a2-swiatlo-reading-check',
  'prompt': 'Jak Paweł zgłasza problem?',
  'options': ['Pisze wiadomość', 'Zostawia kartkę na drzwiach', 'Dzwoni do elektryka'],
  'correct': 0,
  'explanation': 'Jest późno, więc Paweł pisze zamiast dzwonić.',
  'position': 2,
  'is_active': True},
 {'lesson_id': 'a2-swiatlo-reading-check',
  'prompt': 'Kiedy ma przyjść elektryk?',
  'options': ['Tego samego wieczoru', 'Następnego dnia po południu', 'Następnego dnia rano'],
  'correct': 1,
  'explanation': 'Administracja odpisuje rano. Elektryk ma przyjść po południu.',
  'position': 3,
  'is_active': True},
 {'lesson_id': 'a2-swiatlo-reading-check',
  'prompt': 'Co Paweł widzi wieczorem?',
  'options': ['Przycisk zniknął', 'Wciąż jest ciemno', 'Światło się zapala'],
  'correct': 2,
  'explanation': 'Po powrocie z pracy Paweł naciska przycisk i światło działa.',
  'position': 4,
  'is_active': True})


def seed_a2_reading(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    ReadingText = apps.get_model("learning", "ReadingText")
    Lesson = apps.get_model("learning", "Lesson")
    Question = apps.get_model("learning", "Question")
    for item in LESSONS:
        Lesson.objects.get_or_create(id=item["id"], defaults={k: v for k,v in item.items() if k != "id"})
    for item in QUESTIONS:
        Question.objects.get_or_create(lesson_id=item["lesson_id"], position=item["position"], defaults={
            k: v for k,v in item.items() if k not in ("lesson_id", "position")
        })
    for item in READINGS:
        defaults = {key: value for key, value in item.items() if key != "id"}
        ReadingText.objects.get_or_create(id=item["id"], defaults=defaults)


def remove_a2_reading(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        apps.get_model("learning", "ReadingText").objects.filter(id__in=[item["id"] for item in READINGS]).delete()
        apps.get_model("learning", "Lesson").objects.filter(id__in=[item["id"] for item in LESSONS]).delete()


class Migration(migrations.Migration):
    dependencies = [("learning", "0129_expand_c1_readings")]
    operations = [migrations.RunPython(seed_a2_reading, remove_a2_reading)]
