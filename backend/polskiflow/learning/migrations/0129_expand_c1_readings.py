"""Expand all 10 Polish C1 reading texts to rich 5-paragraph CEFR C1 passages."""
from django.db import migrations

EXPANDED_C1_PARAGRAPHS = {
  "c11-tekst": [
    "Redaktorka przygotowała trzy wersje tej samej wiadomości: do przyjaciela, zespołu i urzędu. Wszystkie dotyczyły zmiany terminu spotkania oraz przekazania niezbędnych dokumentów, jednak odmienny kontekst sytuacyjny wymagał zupełnie innego podejścia, aby trafnie dostosować wypowiedź.",
    "Wersja potoczna była krótka i bezpośrednia, lecz w urzędzie brzmiałaby niestosownie. Luźne zwroty i skróty pozwalały skrócić dystans w rozmowie z przyjacielem, ale w instytucji mogłyby sugerować brak szacunku wobec procedur oraz rozmówcy.",
    "Tekst oficjalny zawierał zwrot grzecznościowy i precyzyjny cel, ale nie był chłodny. Redaktorka świadomie wybrała neutralny, uporządkowany język, który pomagał zachować dystans, a jednocześnie ułatwiał szybkie zrozumienie prośby bez zbędnego żargonu kancelaryjnego.",
    "Redaktorka zauważyła, że nadmierna uprzejmość może brzmieć protekcjonalnie. Zbyt rozbudowane formuły przeprosin i sztuczna uniżoność odwracały uwagę od meritum, dlatego musiała przeredagować szkic dla zespołu, aby wyważyć ton i zachować partnerską klarowność.",
    "Dobry rejestr nie polega na trudnych słowach, tylko na świadomym dopasowaniu tonu do adresata. Odpowiedni dobór słów, proporcja między bezpośredniością a dystansem oraz jasna struktura sprawiają, że komunikat pozostaje wiarygodny w każdej sytuacji."
  ],
  "c12-tekst": [
    "Rada debatowała nad ograniczeniem ruchu w centrum i analizowała kilka sprzecznych danych. Jedne opracowania wskazywały na spadek hałasu oraz emisji spalin, natomiast inne ostrzegały przed utrudnieniami dla małych firm działających przy głównych ulicach.",
    "Zwolennicy wskazali poprawę jakości powietrza, przyznając zarazem, że dostawy mogą być trudniejsze. Zgłosili wyraźne zastrzeżenie, że bez elastycznych okien czasowych dla zaopatrzenia projekt straci poparcie lokalnych kupców, choć z dużym prawdopodobieństwem poprawi komfort pieszych.",
    "Przeciwnicy przedstawili kontrargument dotyczący kosztów, lecz pojedynczy przykład nie przesądzał wyniku. Powołanie się na jeden sklep zamknięty po remoncie innego placu nie wystarczało, by obalić zarzut dotyczący nadmiernego hałasu i smogu, a uogólnianie takiego przypadku stanowiłoby nadużycie.",
    "Ekspert zważył argumenty i oddzielił przesłanki od założeń, których raport nie potwierdzał. Sprawdził metodologię pomiarów oraz tok rozumowania obu stron; tym niemniej zaznaczył, że obecne statystyki nie odpowiadają jeszcze na pytanie o zachowania kierowców spoza dzielnicy.",
    "Wniosek poparł pilotaż o tyle, o ile miasto równolegle zbada dostępność i skutki dla handlu. Taka warunkowa formuła stanowiła uprawniony wniosek z dostępnych badań i pozwalała niuansować stanowisko rady przed podjęciem trwałej decyzji."
  ],
  "c13-tekst": [
    "Studentka porównała dwa komentarze o tej samej zmianie w mieście. Oba teksty dotyczyły przebudowy ruchliwej alei oraz poszerzenia chodników, lecz prowadziły czytelników do zupełnie przeciwnych ocen sensu całej inwestycji oraz intencji jej inicjatorów.",
    "Pierwszy tekst pozornie neutralnie wyliczał koszty, lecz pomijał korzyści i głosy mieszkańców. Suche zestawienie wydatków budowało wrażenie obiektywizmu, ale konsekwentne pominięcie danych o bezpieczeństwie sprawiało, że bilans projektu wyglądał wyłącznie jak obciążenie dla budżetu.",
    "Drugi używał ironicznych pytań, dlatego jego wydźwięk był wyraźnie wartościujący. Choć autor unikał otwartych oskarżeń, ironiczny ton i podchwytliwe sformułowania miały sugerować niekompetencję urzędników oraz podważać sens konsultacji przeprowadzonych przed remontem.",
    "Studentka zbadała dobór przykładów, źródła i ramę interpretacyjną zamiast zgadywać poglądy autora. Sprawdziła wiarygodność cytowanych ekspertów oraz założenie ukryte w obu artykułach, aby dokładnie opisać przyjętą strategię i rzetelnie odczytać intencję obu tekstów.",
    "Uznała, że analityczne czytanie oddziela treść jawną od wniosku sugerowanego przez strukturę tekstu. Dopiero taka lektura pozwala dostrzec wniosek implicytny, nazwać przyjęty punkt widzenia i świadomie ocenić, jak układ informacji kieruje odbiorem czytelnika."
  ],
  "c14-tekst": [
    "Analityczka miała wyjaśnić mieszkańcom raport o retencji wody, pełen terminów technicznych. Dokument liczył kilkadziesiąt stron i był napisany dla inżynierów, więc jej zadaniem było przełożyć na prosty język najważniejsze ustalenia, a zarazem wiernie oddać sens opracowania.",
    "Najpierw wydobyła sedno: więcej zieleni spowalnia odpływ i zmniejsza ryzyko lokalnych podtopień. Zamiast zaczynać od wykresów hydrologicznych, potrafiła uporządkować informacje tak, by odbiorca niespecjalistyczny od razu zobaczył związek między drzewami, nieprzepuszczalnym asfaltem a przepełnioną kanalizacją.",
    "Podała analogię do gąbki, ale zaznaczyła, że park nie zatrzyma każdej ulewy. Obraz gleby chłonącej deszcz pomógł objaśnić pojęcie retencji, jednak analityczka musiała zachować zastrzeżenie i uniknąć uproszczenia, wskazując granice skuteczności przy ekstremalnych burzach.",
    "Pominęła wzory, zachowała natomiast liczby potrzebne do porównania wariantów i objaśniła ich zależność. Świadoma decyzja, aby pominąć detal obliczeniowy i stopniować trudność, pozwoliła mieszkańcom zrozumieć, jak koszt inwestycji przekłada się na pojemność zbiorników.",
    "Na końcu poprosiła odbiorców o własne podsumowanie, aby sprawdzić zrozumienie bez infantylizowania rozmowy. Dzięki temu mogła skutecznie pośredniczyć między ekspertami a sąsiadami, rozwiać pozostałe wątpliwości i wspólnie zebrać najważniejsze konsekwencje wyboru."
  ],
  "c15-tekst": [
    "Marta redagowała esej o pracy zdalnej, opierając się na trzech badaniach o różnych metodach. Chciała przywołać badanie ankietowe, analizę danych firmowych oraz wywiady jakościowe tak, aby wywód wykraczał poza proste streszczenie cudzych publikacji.",
    "W zdaniu tematycznym każdego akapitu nazywała problem, a następnie zestawiała zgodne i sprzeczne wyniki. Dzięki temu każdy akapit problemowy odpowiadał na konkretne pytanie badawcze, a starannie dobrany łącznik sygnalizował relację między kolejnymi dowodami.",
    "Nie streszczała źródeł osobno: budowała syntezę, wskazywała ograniczenia prób i doprecyzowała własną tezę. Zestawienie materiałów pozwoliło jej zastrzec, że wzrost samodzielności w domu nie musi oznaczać łatwiejszej współpracy w nowo utworzonych zespołach.",
    "Argument poboczny dotyczący kosztów utrzymania biura przeniosła do przypisu, ponieważ zakłócał spójność wywodu i hierarchię informacji. Krótki odsyłacz zachował ciekawy wątek dla dociekliwego czytelnika, nie rozbijając jednak głównej linii analizy ani rytmu argumentacji.",
    "Konkluzja nie powtarzała wstępu, lecz odpowiadała na pytanie i formułowała ostrożny dalszy wniosek. Marta zadbała też, aby unikać powtórzeń i podczas końcowej korekty precyzyjnie wskazała, jakie długofalowe obserwacje warto jeszcze przeprowadzić."
  ],
  "c16-tekst": [
    "Ekspertka przedstawiła zarządowi plan migracji systemu, zaczynając od warunków brzegowych i zakresu odpowiedzialności. Już na wstępie omówiła wykonalność projektu, maksymalny czas przerwy technicznej oraz podział ról między zespołami, aby uniknąć późniejszych nieporozumień.",
    "Zamiast obiecywać bezproblemowy termin, oszacowała nakład oraz trzy ryzyka operacyjne wraz z prawdopodobieństwem. Wskazała możliwe opóźnienia w integracji baz danych, błędy uprawnień i potrzebę szkoleń, podając przy każdym scenariuszu konkretny wpływ na harmonogram.",
    "Działy miały rozbieżne oczekiwania, więc uzgodniła mierzalne kryteria i wyraźny punkt decyzyjny. Kiedy pojawiła się rozbieżność między presją sprzedaży a wymogami bezpieczeństwa, wspólnie określono progi akceptacji oraz mierzalny rezultat każdego etapu.",
    "Negocjacje dotyczyły nie celu, lecz kolejności etapów, poufności danych i wariantu awaryjnego. Udało się wynegocjować realistyczny harmonogram testów, zastrzec poufność rekordów klientów oraz spisać procedurę powrotu, by pojedyncza usterka nie mogła doprowadzić do eskalacji.",
    "Rekomendacja była stanowcza, ale wskazywała granice ekspertyzy oraz osobę ponoszącą odpowiedzialność końcową. Ekspertka jasno oddzieliła swoją ocenę techniczną od wyboru biznesowego, wyraźnie zaznaczając, że ostateczna decyzja i akceptacja ryzyka należą do zarządu."
  ],
  "c17-tekst": [
    "W opowiadaniu fikcyjnej autorki narrator opisuje pusty dworzec, lecz stopniowo ujawnia własny udział w wydarzeniach. Z początku wydaje się wyłącznie chłodnym obserwatorem nocnego peronu, jednak drobne wahania w relacji zdradzają, że to narrator niewiarygodny.",
    "Krótkie zdania przyspieszają tempo przed przyjazdem pociągu, a rozbudowane metafory zatrzymują czas we wspomnieniach. Wyraźny kontrast składniowy kształtuje rytm zdania i obrazowanie, oddając napięcie oczekiwania na przemian z ciężarem wracającej pamięci.",
    "Powracający obraz zegara można odczytać jako znak winy, choć tekst nie przesądza jednej interpretacji. Celowa wieloznaczność tego motywu oraz subtelne porównanie tykania wskazówek do kroków na korytarzu pozostawiają miejsce na kilka równie spójnych odczytań.",
    "Czytelnik wie więcej niż bohater, dlatego jego pewne deklaracje tworzą ironię dramatyczną i podważają wiarygodność głosu. Wcześniejsze wzmianki o zaginionym liście oraz dyskretna stylizacja wypowiedzi sprawiają, że głos bohatera brzmi defensywnie właśnie wtedy, gdy próbuje wydać się szczery.",
    "Punkt kulminacyjny pozostaje eliptyczny; niedopowiedzenie zmusza odbiorcę do połączenia perspektyw i oceny narratora. Zastosowana w finale elipsa nie rozstrzyga sporu za czytelnika, lecz skłania go do uważnego powrotu do wcześniejszych szczegółów tekstu."
  ],
  "c18-tekst": [
    "Mieszkańcy debatowali o przebudowie placu, a moderatorka najpierw nazwała interesariuszy i zasady rozmowy. Wymieniła lokatorów okolicznych kamienic, drobnych przedsiębiorców, seniorów oraz rowerzystów, a następnie ustaliła przejrzyste ramy debaty, aby łatwiej było zrównoważyć interesy wszystkich grup.",
    "Oś sporu dotyczyła miejsc parkingowych, jednak obie strony uznawały bezpieczeństwo pieszych za obszar zgody. Choć emocje wokół dojazdu samochodów były bardzo silne, wspólna troska o bezpieczne przejścia oraz spokojniejszy ruch otworzyła drogę do rzeczowej rozmowy.",
    "Moderatorka oddała sprawiedliwość argumentowi mniejszości i zatrzymała wypowiedź, która eskalowała konflikt. Uważnie wysłuchała postulatów osób o ograniczonej mobilności, nadając im równorzędną wagę, lecz stanowczo przerwała osobiste zarzuty podnoszące napięcie na sali.",
    "Podsumowanie robocze rozdzieliło fakty, wartości i kwestie wymagające danych, dzięki czemu źródło sporu stało się czytelne. Zamiast ukrywać różnice, prowadząca pomogła nazwać napięcie i wskazała, których pomiarów ruchu oraz dostaw wciąż brakuje, by wypracować kompromis.",
    "Głosowanie odroczono do konsultacji, ale ustalono warunki konieczne pilotażu i sposób oceny kompromisu. Przejrzysta procedura pozwoliła odroczyć decyzję bez poczucia porażki i określiła mierzalne kryteria, które w przyszłości mogą legitymizować wybór władz miasta."
  ],
  "c19-tekst": [
    "Redakcja otrzymała depeszę o nowym programie transportowym i przygotowała z niej trzy materiały. Zespół chciał sprawdzić, jak odmienna konwencja gatunkowa wpływa na układ treści, gdy to samo źródło trafia do różnych kanałów i odbiorców.",
    "Krótka wiadomość zaczynała się od neutralnego leadu, podczas gdy felieton wyostrzał tezę i oceniał decyzję władz. Pierwszy tekst skupiał się na podstawowych faktach i harmonogramie zmian, natomiast drugi budował wyrazistą ramę przekazu opartą na osobistej argumentacji autora.",
    "Post w mediach społecznościowych wymagał skrótu, lecz redaktorka usunęła nagłówek, który sugerował skutek niepotwierdzony w danych. Uznała, że tak wartościująca formuła i zbyt śmiały skrót myślowy mogłyby wprowadzić odbiorców w błąd oraz zmusić redakcję do publikacji sprostowania.",
    "W każdym gatunku zachowała liczby, źródło i zastrzeżenia, dbając o jasny podział między opinią a informacją. Odpowiedzialność redakcyjna wymagała także rzetelnej weryfikacji cytatów oraz tego, by czytelnik potrafił bez wysiłku oddzielić komentarz od relacji faktograficznej.",
    "Ćwiczenie pokazało, że zmiana formy wpływa na wybór wątków i ton, ale nie powinna zniekształcać faktów. Można świadomie przekształcić gatunek i dopasować selekcję informacji do formatu, lecz nadrzędnym obowiązkiem autora pozostaje zachować sens przekazu."
  ],
  "c110-tekst": [
    "Zespół kończący poziom C1 badał, jak miasto może jasno informować mieszkańców o falach upałów. Już na pierwszym spotkaniu doprecyzowano zakres projektu oraz pytanie przewodnie, koncentrując się na praktycznych komunikatach ostrzegawczych zamiast na ogólnej debacie klimatycznej.",
    "Uczestnicy porównali dane, komunikaty urzędu i wywiady, a rozbieżności opisali zamiast ukrywać je w jednej średniej. Taka triangulacja źródeł ujawniła, że choć ostrzeżenia meteorologiczne pojawiały się wcześnie, wielu mieszkańców nie rozumiało technicznych zaleceń ani lokalizacji punktów chłodzenia.",
    "Powstały trzy wersje materiału: raport analityczny, krótka informacja publiczna i prezentacja dla osób starszych. Każdy wariant łączył rzetelną syntezę ustaleń z potrzebami konkretnej grupy, a zwięzły materiał pomocniczy porządkował najważniejsze numery alarmowe i proste wskazówki.",
    "Podczas wystąpienia zespół odpowiedział na zarzut zbyt małej próby, uznał ograniczenie i sformułował wniosek warunkowy. Dzięki wcześniejszej próbie generalnej obrona projektu przebiegła spokojnie: autorzy nie uogólniali wyników ponad miarę, lecz zaproponowali lokalny pilotaż przed wdrożeniem.",
    "Samoocena wykazała, że projekt łączył precyzję, mediację i odpowiedzialność za odbiorcę, a dalszym kierunkiem stały się testy z użytkownikami. Zespół uwzględnił także krytyczną informację zwrotną od recenzentów i sprawdził każdą decyzję pod kątem przyjętych kryteriów oceny."
  ]
}

ORIGINAL_C1_PARAGRAPHS = {
  "c11-tekst": [
    "Redaktorka przygotowała trzy wersje tej samej wiadomości: do przyjaciela, zespołu i urzędu.",
    "Wersja potoczna była krótka i bezpośrednia, lecz w urzędzie brzmiałaby niestosownie.",
    "Tekst oficjalny zawierał zwrot grzecznościowy i precyzyjny cel, ale nie był chłodny.",
    "Redaktorka zauważyła, że nadmierna uprzejmość może brzmieć protekcjonalnie.",
    "Dobry rejestr nie polega na trudnych słowach, tylko na świadomym dopasowaniu tonu do adresata."
  ],
  "c12-tekst": [
    "Rada debatowała nad ograniczeniem ruchu w centrum i analizowała kilka sprzecznych danych.",
    "Zwolennicy wskazali poprawę jakości powietrza, przyznając zarazem, że dostawy mogą być trudniejsze.",
    "Przeciwnicy przedstawili kontrargument dotyczący kosztów, lecz pojedynczy przykład nie przesądzał wyniku.",
    "Ekspert zważył argumenty i oddzielił przesłanki od założeń, których raport nie potwierdzał.",
    "Wniosek poparł pilotaż o tyle, o ile miasto równolegle zbada dostępność i skutki dla handlu."
  ],
  "c13-tekst": [
    "Studentka porównała dwa komentarze o tej samej zmianie w mieście.",
    "Pierwszy tekst pozornie neutralnie wyliczał koszty, lecz pomijał korzyści i głosy mieszkańców.",
    "Drugi używał ironicznych pytań, dlatego jego wydźwięk był wyraźnie wartościujący.",
    "Studentka zbadała dobór przykładów, źródła i ramę interpretacyjną zamiast zgadywać poglądy autora.",
    "Uznała, że analityczne czytanie oddziela treść jawną od wniosku sugerowanego przez strukturę tekstu."
  ],
  "c14-tekst": [
    "Analityczka miała wyjaśnić mieszkańcom raport o retencji wody, pełen terminów technicznych.",
    "Najpierw wydobyła sedno: więcej zieleni spowalnia odpływ i zmniejsza ryzyko lokalnych podtopień.",
    "Podała analogię do gąbki, ale zaznaczyła, że park nie zatrzyma każdej ulewy.",
    "Pominęła wzory, zachowała natomiast liczby potrzebne do porównania wariantów i objaśniła ich zależność.",
    "Na końcu poprosiła odbiorców o własne podsumowanie, aby sprawdzić zrozumienie bez infantylizowania rozmowy."
  ],
  "c15-tekst": [
    "Marta redagowała esej o pracy zdalnej, opierając się na trzech badaniach o różnych metodach.",
    "W zdaniu tematycznym każdego akapitu nazywała problem, a następnie zestawiała zgodne i sprzeczne wyniki.",
    "Nie streszczała źródeł osobno: budowała syntezę, wskazywała ograniczenia prób i doprecyzowała własną tezę.",
    "Argument poboczny przeniosła do przypisu, ponieważ zakłócał spójność wywodu i hierarchię informacji.",
    "Konkluzja nie powtarzała wstępu, lecz odpowiadała na pytanie i formułowała ostrożny dalszy wniosek."
  ],
  "c16-tekst": [
    "Ekspertka przedstawiła zarządowi plan migracji systemu, zaczynając od warunków brzegowych i zakresu odpowiedzialności.",
    "Zamiast obiecywać bezproblemowy termin oszacowała nakład oraz trzy ryzyka operacyjne wraz z prawdopodobieństwem.",
    "Działy miały rozbieżne oczekiwania, więc uzgodniła mierzalne kryteria i wyraźny punkt decyzyjny.",
    "Negocjacje dotyczyły nie celu, lecz kolejności etapów, poufności danych i wariantu awaryjnego.",
    "Rekomendacja była stanowcza, ale wskazywała granice ekspertyzy oraz osobę ponoszącą odpowiedzialność końcową."
  ],
  "c17-tekst": [
    "W opowiadaniu fikcyjnej autorki narrator opisuje pusty dworzec, lecz stopniowo ujawnia własny udział w wydarzeniach.",
    "Krótkie zdania przyspieszają rytm przed przyjazdem pociągu, a rozbudowane metafory zatrzymują czas we wspomnieniach.",
    "Powracający obraz zegara można odczytać jako znak winy, choć tekst nie przesądza jednej interpretacji.",
    "Czytelnik wie więcej niż bohater, dlatego jego pewne deklaracje tworzą ironię dramatyczną i podważają wiarygodność głosu.",
    "Punkt kulminacyjny pozostaje eliptyczny; niedopowiedzenie zmusza odbiorcę do połączenia perspektyw i oceny narratora."
  ],
  "c18-tekst": [
    "Mieszkańcy debatowali o przebudowie placu, a moderatorka najpierw nazwała interesariuszy i ramy rozmowy.",
    "Oś sporu dotyczyła miejsc parkingowych, jednak obie strony uznawały bezpieczeństwo pieszych za obszar zgody.",
    "Moderatorka oddała sprawiedliwość argumentowi mniejszości i zatrzymała wypowiedź, która eskalowała konflikt.",
    "Podsumowanie robocze rozdzieliło fakty, wartości i kwestie wymagające danych, dzięki czemu napięcie stało się czytelne.",
    "Decyzję odroczono do konsultacji, ale ustalono warunki konieczne pilotażu i sposób oceny kompromisu."
  ],
  "c19-tekst": [
    "Redakcja otrzymała depeszę o nowym programie transportowym i przygotowała z niej trzy materiały.",
    "Krótka wiadomość zaczynała się od neutralnego leadu, podczas gdy felieton wyostrzał tezę i oceniał decyzję władz.",
    "Post w mediach społecznościowych wymagał skrótu, lecz redaktorka usunęła nagłówek, który sugerował skutek niepotwierdzony w danych.",
    "W każdym gatunku zachowała liczby, źródło i zastrzeżenia; komentarz został wyraźnie oddzielony od informacji.",
    "Ćwiczenie pokazało, że przekształcenie gatunku zmienia selekcję i ton, ale nie powinno zmieniać sensu faktów."
  ],
  "c110-tekst": [
    "Zespół kończący poziom C1 badał, jak miasto może jasno informować mieszkańców o falach upałów.",
    "Uczestnicy porównali dane, komunikaty urzędu i wywiady, a rozbieżności opisali zamiast ukrywać je w jednej średniej.",
    "Powstały trzy wersje materiału: raport analityczny, krótka informacja publiczna i prezentacja dla osób starszych.",
    "Podczas obrony zespół odpowiedział na zarzut zbyt małej próby, uznał ograniczenie i sformułował wniosek warunkowy.",
    "Samoocena wykazała, że projekt łączył precyzję, mediację i odpowiedzialność za odbiorcę, a dalszym kierunkiem stały się testy z użytkownikami."
  ]
}


def expand_c1_readings(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    ReadingText = apps.get_model("learning", "ReadingText")
    for text_id, paragraphs in EXPANDED_C1_PARAGRAPHS.items():
        ReadingText.objects.filter(pk=text_id).update(paragraphs=paragraphs)


def revert_c1_readings(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    ReadingText = apps.get_model("learning", "ReadingText")
    for text_id, paragraphs in ORIGINAL_C1_PARAGRAPHS.items():
        ReadingText.objects.filter(pk=text_id).update(paragraphs=paragraphs)


class Migration(migrations.Migration):
    dependencies = [("learning", "0128_live_retention_evidence")]
    operations = [migrations.RunPython(expand_c1_readings, revert_c1_readings)]
