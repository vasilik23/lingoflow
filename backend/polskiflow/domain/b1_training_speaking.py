"""Original guided speaking tasks; no claim of official assessment."""

from dataclasses import dataclass

PREPARATION_SECONDS = 120
SHARED_IMAGE = "polskiflow/speaking-neighbourhood-v1.jpg"
SHARED_IMAGE_ALT = "Учебная иллюстрация: подготовка соседской встречи у дома культуры."
SHARED_IMAGE_DESCRIPTION = (
    "Na placu przed domem kultury ludzie przygotowują spotkanie. Dwie osoby ustawiają stół, "
    "jedna wiesza plakat, a rodzic i dziecko niosą pudełka książek. Obok stoją krzesła. "
    "Drzwi budynku są otwarte; na niebie widać ciemne chmury."
)


@dataclass(frozen=True)
class SpeakingTask:
    id: str
    title: str
    prompt: str
    checklist: tuple[str, ...]
    image: str = ""
    image_alt: str = ""
    image_description: str = ""
    dialogue_turns: tuple[str, ...] = ()


_VARIANT_SPEAKING = {
    "b1-weekly-v1": {
        "situation_text": SpeakingTask(
            "situation",
            "Opis sytuacji i przewidywanie",
            "Wyobraź sobie następującą sytuację: na placu przed domem kultury kilka osób przygotowuje spotkanie sąsiedzkie. "
            "Dwie osoby ustawiają stoły, jedna rozwiesza plan wydarzenia, a rodzic z dzieckiem przynosi pudełko książek. "
            "Na niebie pojawiają się ciemne chmury. Opisz działania uczestników, wyjaśnij, po co organizują spotkanie, "
            "i zaproponuj, co mogą zrobić, jeśli zacznie padać. Mów przez 1–2 minuty.",
            ("Opisz działania osób i cel spotkania.", "Przedstaw możliwy problem i konkretne rozwiązanie."),
        ),
        "situation_interactive": SpeakingTask(
            "situation",
            "Opis ilustracji i przewidywanie",
            "Spójrz na ilustrację. Opisz miejsce i działania osób. Wyjaśnij, jaki może być cel spotkania, "
            "i zaproponuj, co uczestnicy mogą zrobić, jeśli zacznie padać. Mów przez 1–2 minuty.",
            ("Opisz działania osób i cel spotkania.", "Przedstaw możliwy problem i konkretne rozwiązanie."),
            image=SHARED_IMAGE,
            image_alt=SHARED_IMAGE_ALT,
            image_description=SHARED_IMAGE_DESCRIPTION,
        ),
        "dialogue_text": SpeakingTask(
            "dialogue",
            "Samodzielna próba dialogu",
            "Chcesz zapisać się na kurs w domu kultury, ale pracujesz do siedemnastej. "
            "Odpowiedz na dwie wydrukowane kwestie pracownika, a następnie zadaj własne pytanie. "
            "Pracownik: „Zajęcia zaczynają się w środy o szesnastej. Czy ten termin Panu lub Pani odpowiada?” "
            "Pracownik: „Mamy również grupę sobotnią. Co jeszcze chciałby Pan lub chciałaby Pani wiedzieć?” "
            "Wyjaśnij swoją sytuację, odnieś się do drugiej propozycji i zapytaj o koszt lub materiały. Mów przez 1–2 minuty.",
            ("Odpowiedz na obie kwestie, wyjaśniając swoje ograniczenie.", "Odnieś się do alternatywy i zadaj własne pytanie."),
        ),
        "dialogue_interactive": SpeakingTask(
            "dialogue",
            "Rozmowa w domu kultury",
            "Chcesz zapisać się na kurs w domu kultury, ale pracujesz do siedemnastej. "
            "Odpowiadaj na kolejne pytania pracownika. Wyjaśnij swoje ograniczenie, odnieś się do alternatywy "
            "i zapytaj o koszt lub materiały. Mów przez 1–2 minuty.",
            ("Odpowiedz na obie kwestie, wyjaśniając swoje ograniczenie.", "Odnieś się do alternatywy i zadaj własne pytanie."),
            dialogue_turns=(
                "Dzień dobry. Zajęcia zaczynają się w środy o szesnastej. Czy ten termin Pani/Panu odpowiada?",
                "Rozumiem. Mamy również grupę sobotnią, która spotyka się o dziesiątej. Czy pasowałby Pani/Panu taki termin?",
                "Co jeszcze chciałaby Pani / chciałby Pan wiedzieć przed zapisaniem się na kurs?",
            ),
        ),
    },
    "b1-weekly-v2": {
        "situation_text": SpeakingTask(
            "situation",
            "Opis sytuacji i organizacja pracy",
            "Wyobraź sobie następującą sytuację: w małej bibliotece dzielnicowej wolontariusze przygotowują wieczorną wymianę książek. "
            "Dwie osoby układają regały, jedna przygotowuje zapisy na warsztaty, a przy wejściu już czekają pierwsi czytelnicy. "
            "Nagle okazuje się, że zabrakło krzeseł i mikrofon nie działa. Opisz sytuację, wyjaśnij, dlaczego takie wydarzenia są potrzebne, "
            "i zaproponuj, jak podzielić zadania w zespole. Mów przez 1–2 minuty.",
            ("Opisz sytuację oraz znaczenie wydarzenia dla mieszkańców.", "Zaproponuj podział zadań i praktyczne rozwiązanie problemu."),
        ),
        "situation_interactive": SpeakingTask(
            "situation",
            "Opis ilustracji i podział zadań",
            "Spójrz na ilustrację. Opisz, kto pomaga w przygotowaniach i jakie zadania wykonują poszczególne osoby. "
            "Wyjaśnij, dlaczego sąsiedzka wymiana książek ma wartość dla okolicy, i zaproponuj, co jeszcze warto przygotować przed przyjściem gości. Mów przez 1–2 minuty.",
            ("Opisz role uczestników widocznych na ilustracji.", "Wyjaśnij wartość inicjatywy i zaproponuj kolejny krok organizacyjny."),
            image=SHARED_IMAGE,
            image_alt=SHARED_IMAGE_ALT,
            image_description=SHARED_IMAGE_DESCRIPTION,
        ),
        "dialogue_text": SpeakingTask(
            "dialogue",
            "Samodzielna próba dialogu",
            "Chcesz zarezerwować cichą salę do pracy w bibliotece miejskiej na czwartek po osiemnastej, ale sala główna jest zajęta. "
            "Odpowiedz na dwie wydrukowane kwestie bibliotekarza, a następnie zadaj własne pytanie. "
            "Bibliotekarz: „W czwartek o osiemnastej duża czytelnia jest zajęta przez klub książki. Czy pasuje Panu lub Pani inny dzień?” "
            "Bibliotekarz: „Mamy wolny pokój do pracy na drugim piętrze od osiemnastej trzydzieści. Czy chciałby Pan lub chciałaby Pani go zarezerwować?” "
            "Wyjaśnij, dlaczego potrzebujesz czwartkowego terminu, odnieś się do pokoju na drugim piętrze i zapytaj o dostęp do internetu lub godzinę zamknięcia. Mów przez 1–2 minuty.",
            ("Wyjaśnij powód wyboru terminu i zareaguj na alternatywę.", "Zadaj własne praktyczne pytanie o warunki korzystania z sali."),
        ),
        "dialogue_interactive": SpeakingTask(
            "dialogue",
            "Rozmowa w bibliotece miejskiej",
            "Chcesz zarezerwować ciche miejsce do pracy lub nauki w bibliotece miejskiej w czwartek wieczorem. "
            "Odpowiadaj na kolejne pytania bibliotekarza. Wyjaśnij, dlaczego zależy ci na czwartku, odnieś się do nowej propozycji "
            "i zapytaj o internet albo godzinę zamknięcia. Mów przez 1–2 minuty.",
            ("Wyjaśnij powód wyboru terminu i zareaguj na alternatywę.", "Zadaj własne praktyczne pytanie o warunki korzystania z sali."),
            dialogue_turns=(
                "Dzień dobry. W czwartek o osiemnastej duża czytelnia jest zajęta przez klub książki. Czy może Pani/Pan przyjść w inny dzień?",
                "Rozumiem. Od osiemnastej trzydzieści mamy wolny mniejszy pokój na drugim piętrze. Czy taki wariant Pani/Panu odpowiada?",
                "Czy przed potwierdzeniem rezerwacji ma Pani/Pan jeszcze jakieś pytania dotyczące zasad korzystania z biblioteki?",
            ),
        ),
    },
    "b1-weekly-v3": {
        "situation_text": SpeakingTask(
            "situation",
            "Opis sytuacji i rozwiązanie trudności",
            "Wyobraź sobie następującą sytuację: w sobotnie przedpołudnie mieszkańcy osiedla spotykają się na podwórku, "
            "żeby założyć wspólny ogród i uporządkować ławki. Część osób przyniosła rośliny i narzędzia, ale dwóch sąsiadów "
            "obawia się hałasu pod oknami. Opisz przygotowania, przedstaw argumenty obu stron i zaproponuj zasady, "
            "które pomogą pogodzić mieszkańców. Mów przez 1–2 minuty.",
            ("Opisz przygotowania i oba punkty widzenia.", "Zaproponuj konkretne zasady korzystania ze wspólnej przestrzeni."),
        ),
        "situation_interactive": SpeakingTask(
            "situation",
            "Opis ilustracji i ocena pomysłu",
            "Spójrz na ilustrację. Opisz atmosferę oraz sposób przygotowania placu przed domem kultury. "
            "Zastanów się, jak zachęcić nowych mieszkańców dzielnicy do udziału w takim spotkaniu, "
            "i powiedz, jak zaplanować alternatywę na wypadek złej pogody. Mów przez 1–2 minuty.",
            ("Opisz atmosferę miejsca i przygotowania ze zdjęcia.", "Zaproponuj sposób zaproszenia sąsiadów oraz plan awaryjny."),
            image=SHARED_IMAGE,
            image_alt=SHARED_IMAGE_ALT,
            image_description=SHARED_IMAGE_DESCRIPTION,
        ),
        "dialogue_text": SpeakingTask(
            "dialogue",
            "Samodzielna próba dialogu",
            "Dzwonisz lub przychodzisz do administracji osiedla, ponieważ chcesz zorganizować w sobotę sąsiedzką wymianę roślin i książek na podwórku. "
            "Odpowiedz na dwie wydrukowane kwestie pracownika administracji, a następnie zadaj własne pytanie. "
            "Pracownik: „W sobotę rano zaplanowaliśmy sprzątanie podwórka do godziny jedenastej. O której chcą Państwo zacząć spotkanie?” "
            "Pracownik: „Po jedenastej plac będzie wolny, ale musimy ustalić zasady porządku. Co jeszcze chcieliby Państwo uzgodnić?” "
            "Zaproponuj godzinę rozpoczęcia, zapewnij o posprzątaniu po wydarzeniu i zapytaj o dostęp do klucza albo stołów. Mów przez 1–2 minuty.",
            ("Dostosuj godzinę wydarzenia i odnieś się do zasad porządku.", "Zadaj konkretne pytanie organizacyjne."),
        ),
        "dialogue_interactive": SpeakingTask(
            "dialogue",
            "Rozmowa w administracji osiedla",
            "Chcesz uzgodnić z administracją osiedla organizację sobotniego spotkania sąsiedzkiego na wspólnym podwórku. "
            "Odpowiadaj na kolejne pytania pracownika. Dostosuj godzinę rozpoczęcia, odnieś się do utrzymania porządku "
            "i zapytaj o zgodę na ustawienie stołów lub dostęp do świetlicy. Mów przez 1–2 minuty.",
            ("Dostosuj godzinę wydarzenia i odnieś się do zasad porządku.", "Zadaj konkretne pytanie organizacyjne."),
            dialogue_turns=(
                "Dzień dobry. W sobotę do godziny jedenastej trwa sprzątanie podwórka. O której godzinie planuje Pani/Pan rozpocząć spotkanie?",
                "Po dwunastej plac będzie wolny, ale prosimy o dopilnowanie porządku po zakończeniu wydarzenia. Jak chcą Państwo to zorganizować?",
                "Czy potrzebuje Pani/Pan jeszcze jakiejś zgody albo pomocy ze strony administracji?",
            ),
        ),
    },
}


def training_speaking_tasks(variant, content_version, *, interactive=False):
    personal = SpeakingTask(
        "personal",
        "Wypowiedź osobista",
        variant.speaking_prompt,
        ("Uwzględnij wszystkie punkty polecenia.", "Podaj przykład i połącz zdania w spójną wypowiedź."),
    )
    if content_version < 5:
        return (personal,)
    variant_id = getattr(variant, "id", "b1-weekly-v1")
    spec = _VARIANT_SPEAKING.get(variant_id, _VARIANT_SPEAKING["b1-weekly-v1"])
    mode = "interactive" if interactive else "text"
    return (personal, spec[f"situation_{mode}"], spec[f"dialogue_{mode}"])
