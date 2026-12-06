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
                                      'answer': 'Bo musi dłużej zostać w pracy.'}]},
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
                                      'answer': 'Następnego dnia po południu.'}]},
  'position': 1,
  'is_active': True})


def seed_a2_reading(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    ReadingText = apps.get_model("learning", "ReadingText")
    for item in READINGS:
        defaults = {key: value for key, value in item.items() if key != "id"}
        ReadingText.objects.get_or_create(id=item["id"], defaults=defaults)


def remove_a2_reading(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        apps.get_model("learning", "ReadingText").objects.filter(id__in=[item["id"] for item in READINGS]).delete()


class Migration(migrations.Migration):
    dependencies = [("learning", "0129_expand_c1_readings")]
    operations = [migrations.RunPython(seed_a2_reading, remove_a2_reading)]
