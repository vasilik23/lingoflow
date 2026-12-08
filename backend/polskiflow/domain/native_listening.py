"""Bounded listening content and stateless answer evaluation for native clients."""

from dataclasses import dataclass

from polskiflow.audio_cdn import audio_static_url
from polskiflow.domain.practice_listening_media import manifest as practice_manifest, practice_media


_MEDIA_KEYS = {
    "travel-dialogue": "dialogue",
    "neighbourhood-message": "b1",
    "hybrid-work-message": "b2",
    "a1-bakery-order": "a1-bakery-order",
    "a2-dentist-reschedule": "a2-dentist-reschedule",
    "b1-library-membership": "b1-library-membership",
    "b2-urban-trees-consultation": "b2-urban-trees-consultation",
    "c1-energy-transition-debate": "c1-energy-transition-debate",
    "c2-editorial-ethics-panel": "c2-editorial-ethics-panel",
}


def _piper_media_urls(exercise_id: str, lines: tuple[str, ...]) -> dict[str, str]:
    media_name = _MEDIA_KEYS.get(exercise_id)
    if not media_name:
        return {}
    paths = practice_media(media_name, lines)
    if not paths:
        return {}
    clips = practice_manifest()
    return {
        part: audio_static_url(path, version=clips[f"{media_name}-{part}"]["sha256"][:12])
        for part, path in paths.items()
    }


class NativeListeningError(ValueError):
    pass


@dataclass(frozen=True)
class NativeListeningExercise:
    id: str
    title: str
    level: str
    delivery: str
    fragments: tuple[dict, ...]
    questions: tuple[dict, ...]
    media: dict[str, str] | None = None


LISTENING_ITEMS = (
    {"id": "tecza", "audio": "polskiflow/audio/tecza.ogg", "options": ("tęcza", "część", "ciężar"), "answer": "tęcza", "hint": "Słychać nosowe ę i połączenie cz: tę-cza."},
    {"id": "wrobel", "audio": "polskiflow/audio/wrobel.ogg", "options": ("wróbel", "wybór", "wrona"), "answer": "wróbel", "hint": "Początkowe wr- i ó /u/ pomagają rozpoznać słowo wróbel."},
    {"id": "mysz", "audio": "polskiflow/audio/mysz.ogg", "options": ("my", "mysz", "miś"), "answer": "mysz", "hint": "Końcowe sz odróżnia mysz od my i miś."},
)

LISTENING_DIALOGUE = {
    "title": "Spotkanie przed podróżą", "level": "A1–A2",
    "lines": (
        "Cześć, Aniu! O której jedziemy jutro do Krakowa?",
        "Pociąg odjeżdża o ósmej piętnaście. Spotkajmy się o ósmej przed kasą numer trzy.",
        "Dobrze. Kupię bilety przez internet i przyniosę kawę.",
        "Świetnie, a ja wezmę kanapki. Do zobaczenia rano!",
    ),
    "questions": (
        {"id": "dialogue_main", "prompt": "O czym umówili się rozmówcy?", "options": ("Spotkać się przed podróżą do Krakowa", "Kupić produkty wieczorem", "Odwiedzić kasę po pracy"), "answer": "Spotkać się przed podróżą do Krakowa", "explanation": "Ustalają pociąg, czas i miejsce spotkania przed podróżą do Krakowa."},
        {"id": "dialogue_detail", "prompt": "Gdzie się spotkają?", "options": ("W pociągu", "Przed kasą numer trzy", "W kawiarni na dworcu"), "answer": "Przed kasą numer trzy", "explanation": "Ania mówi: „Spotkajmy się o ósmej przed kasą numer trzy”."},
    ),
}

LISTENING_B1 = {
    "title": "Zmiana planu sąsiedzkiego spotkania", "level": "B1",
    "lines": (
        "Dzień dobry, tu Marta z rady osiedla. Dzwonię w sprawie sobotniego spotkania mieszkańców.",
        "Ponieważ prognoza zapowiada silny deszcz, nie spotkamy się w parku, lecz w sali biblioteki przy ulicy Lipowej.",
        "Zaczynamy bez zmian o jedenastej. Najpierw porozmawiamy o nowym placu zabaw, a potem podzielimy się zadaniami przy organizacji pikniku.",
        "Proszę przynieść swoje propozycje i, jeśli to możliwe, potwierdzić udział do piątku wieczorem. Dziękuję i do zobaczenia.",
    ),
    "questions": (
        {"id": "b1_listening_reason", "prompt": "Dlaczego zmieniono miejsce spotkania?", "options": ("Z powodu prognozy silnego deszczu", "Z powodu remontu biblioteki", "Z powodu zmiany godziny"), "answer": "Z powodu prognozy silnego deszczu", "explanation": "Marta wiąże przeniesienie spotkania z prognozą silnego deszczu."},
        {"id": "b1_listening_plan", "prompt": "Co uczestnicy omówią najpierw?", "options": ("Nowy plac zabaw", "Podział zadań przy pikniku", "Godziny pracy biblioteki"), "answer": "Nowy plac zabaw", "explanation": "Słowo „najpierw” wprowadza pierwszy temat: nowy plac zabaw."},
        {"id": "b1_listening_action", "prompt": "Co Marta prosi zrobić do piątku wieczorem?", "options": ("Potwierdzić udział", "Przynieść jedzenie", "Zadzwonić do biblioteki"), "answer": "Potwierdzić udział", "explanation": "Zwrot „potwierdzić udział do piątku wieczorem” wskazuje czynność i termin."},
    ),
}

LISTENING_B2 = {
    "title": "Pilotaż pracy hybrydowej", "level": "B2",
    "lines": (
        "Choć część zespołu proponowała całkowitą pracę zdalną, kierownictwo zdecydowało się na trzymiesięczny pilotaż modelu hybrydowego.",
        "We wtorki wszyscy będą spotykać się w biurze, żeby wspólnie planować projekty, natomiast w pozostałe dni miejsce pracy będzie można wybrać samodzielnie.",
        "Warunkiem udziału jest przestrzeganie zasad bezpieczeństwa danych, zwłaszcza podczas korzystania z sieci poza firmą.",
        "Po zakończeniu pilotażu pracownicy wypełnią anonimową ankietę, a zarząd podejmie ostateczną decyzję na podstawie jej wyników.",
    ),
    "questions": (
        {"id": "b2_listening_model", "prompt": "Jaki model pracy będzie testować firma?", "options": ("Model hybrydowy przez trzy miesiące", "Pełną pracę zdalną bez terminu", "Czterodniowy tydzień pracy"), "answer": "Model hybrydowy przez trzy miesiące", "explanation": "Kierownictwo wybrało trzymiesięczny pilotaż modelu hybrydowego."},
        {"id": "b2_listening_tuesday", "prompt": "Po co zespół spotka się we wtorki w biurze?", "options": ("Na indywidualne rozmowy", "Aby wspólnie planować projekty", "Na szkolenie z bezpieczeństwa"), "answer": "Aby wspólnie planować projekty", "explanation": "Zwrot „żeby wspólnie planować projekty” podaje cel wtorkowych spotkań."},
        {"id": "b2_listening_decision", "prompt": "Na czym będzie oparta ostateczna decyzja?", "options": ("Na wynikach anonimowej ankiety", "Na liczbie dni w biurze", "Na raporcie działu bezpieczeństwa"), "answer": "Na wynikach anonimowej ankiety", "explanation": "Po pilotażu wyniki anonimowej ankiety będą podstawą decyzji."},
    ),
}


LISTENING_A1_EXTRA = {
    "title": "Zakupy w piekarni", "level": "A1",
    "lines": (
        "Dzień dobry! Poproszę jeden mały chleb i dwie bułki z sezamem.",
        "Czy chleb ma być krojony?",
        "Tak, poproszę krojony. Czy jest dziś świeże ciasto z jabłkami?",
        "Tak, właśnie je wyjęliśmy z pieca. Razem będzie osiemnaście złotych.",
    ),
    "questions": (
        {"id": "a1_bakery_items", "prompt": "Co zamawia klient na początku?", "options": ("Mały chleb i dwie bułki z sezamem", "Duży chleb i trzy rogaliki", "Tylko ciasto z jabłkami"), "answer": "Mały chleb i dwie bułki z sezamem", "explanation": "Klient mówi: „Poproszę jeden mały chleb i dwie bułki z sezamem”."},
        {"id": "a1_bakery_price", "prompt": "Ile wynosi cały rachunek?", "options": ("Osiemnaście złotych", "Osiem złotych", "Dwadzieścia osiem złotych"), "answer": "Osiemnaście złotych", "explanation": "Sprzedawczyni podaje kwotę: „Razem będzie osiemnaście złotych”."},
    ),
}

LISTENING_A2_EXTRA = {
    "title": "Przełożenie wizyty u dentysty", "level": "A2",
    "lines": (
        "Dzień dobry, dzwonię, żeby przełożyć moją wizytę z czwartku na przyszły tydzień.",
        "Dobrze, sprawdzę kalendarz. W poniedziałek mamy wolne miejsce o szesnastej trzydzieści, a we wtorek rano o dziewiątej.",
        "We wtorek rano mam ważne spotkanie w pracy, więc wolę poniedziałek po południu.",
        "Zapisane: poniedziałek, szesnasta trzydzieści. Dzień wcześniej wyślemy SMS z przypomnieniem.",
    ),
    "questions": (
        {"id": "a2_dentist_choice", "prompt": "Który termin wybiera pacjent?", "options": ("Poniedziałek o 16:30", "Wtorek o 9:00", "Czwartek po południu"), "answer": "Poniedziałek o 16:30", "explanation": "Pacjent wybiera poniedziałek po południu, ponieważ we wtorek rano ma spotkanie w pracy."},
        {"id": "a2_dentist_reminder", "prompt": "Jak przychodnia przypomni o wizycie?", "options": ("Wyśle SMS dzień wcześniej", "Zadzwoni w poniedziałek rano", "Wyśle list pocztą"), "answer": "Wyśle SMS dzień wcześniej", "explanation": "Recepcja zapowiada: „Dzień wcześniej wyślemy SMS z przypomnieniem”."},
    ),
}

LISTENING_B1_EXTRA = {
    "title": "Zapis do biblioteki i warsztaty", "level": "B1",
    "lines": (
        "Dzień dobry, chciałbym założyć kartę biblioteczną i zapytać o czwartkowe warsztaty językowe.",
        "Do założenia karty wystarczy dokument tożsamości i adres e-mail. Jednorazowo można wypożyczyć pięć książek na trzydzieści dni.",
        "A czy na warsztaty trzeba zapisać się wcześniej, czy można po prostu przyjść?",
        "Ze względu na ograniczoną liczbę miejsc prosimy o rejestrację online do środy wieczorem. Udział jest bezpłatny.",
    ),
    "questions": (
        {"id": "b1_lib_limit", "prompt": "Ile książek można wypożyczyć jednocześnie?", "options": ("Pięć książek na trzydzieści dni", "Trzy książki na dwa tygodnie", "Dziesięć książek na miesiąc"), "answer": "Pięć książek na trzydzieści dni", "explanation": "Bibliotekarka wyjaśnia: „Jednorazowo można wypożyczyć pięć książek na trzydzieści dni”."},
        {"id": "b1_lib_workshops", "prompt": "Jaki jest warunek udziału w warsztatach?", "options": ("Rejestracja online do środy wieczorem", "Opłata przy wejściu", "Wypożyczenie przynajmniej jednej książki"), "answer": "Rejestracja online do środy wieczorem", "explanation": "Udział jest bezpłatny, ale wymaga rejestracji online do środy wieczorem."},
    ),
}

LISTENING_B2_EXTRA = {
    "title": "Konsultacje w sprawie zieleni miejskiej", "level": "B2",
    "lines": (
        "Podczas konsultacji dzielnicowych przedstawiono projekt zastąpienia części betonowego placu nowymi rabatami i drzewami dającymi cień.",
        "Choć większość mieszkańców poparła pomysł, właściciele lokali usługowych obawiali się utrudnień dla samochodów dostawczych.",
        "Architektka zaproponowała kompromis: wyznaczenie utwardzonej zatoki do rozładunku w godzinach porannych oraz zachowanie szerokiego przejścia dla pieszych.",
        "Ostateczny wariant trafi pod głosowanie po dwutygodniowym okresie zbierania uwag pisemnych.",
    ),
    "questions": (
        {"id": "b2_green_concern", "prompt": "Czego obawiali się właściciele lokali usługowych?", "options": ("Utrudnień dla samochodów dostawczych", "Zbyt wysokich kosztów pielęgnacji drzew", "Zmniejszenia liczby ławek na placu"), "answer": "Utrudnień dla samochodów dostawczych", "explanation": "Właściciele lokali obawiali się utrudnień w dojeździe dostaw."},
        {"id": "b2_green_compromise", "prompt": "Na czym polega kompromis zaproponowany przez architektkę?", "options": ("Wyznaczenie porannej zatoki do rozładunku przy szerokim przejściu dla pieszych", "Rezygnacja z sadzenia drzew przy sklepach", "Całkowite zamknięcie placu dla dostaw"), "answer": "Wyznaczenie porannej zatoki do rozładunku przy szerokim przejściu dla pieszych", "explanation": "Architektka połączyła poranną zatokę dostawczą z szerokim przejściem dla pieszych."},
    ),
}

LISTENING_C1 = {
    "title": "Debata o transformacji energetycznej gmin", "level": "C1",
    "lines": (
        "Choć przejście na odnawialne źródła energii obniża koszty ogrzewania w długiej perspektywie, mniejsze gminy wskazują na wysoką barierę nakładów początkowych.",
        "Ekspertka ds. finansów publicznych podkreśliła, że samo przyznanie dotacji nie wystarczy, jeśli samorządy nie mają zaplecza technicznego do przygotowania przetargów.",
        "W konsekwencji zaproponowano utworzenie regionalnego biura wsparcia, które koordynowałoby wspólne zakupy oraz nadzór nad modernizacją budynków.",
        "Krytycy zastrzegli jednak, że centralizacja postępowań może wydłużyć harmonogram, o ile nie powstaną przejrzyste terminy rozpatrywania wniosków.",
    ),
    "questions": (
        {"id": "c1_energy_bottleneck", "prompt": "Na jakie ograniczenie poza samymi dotacjami zwraca uwagę ekspertka?", "options": ("Brak zaplecza technicznego gmin do przygotowania przetargów", "Niski poziom zainteresowania mieszkańców", "Zbyt szybkie tempo zmian przepisów budowlanych"), "answer": "Brak zaplecza technicznego gmin do przygotowania przetargów", "explanation": "Ekspertka wskazuje, że dotacje nie wystarczą bez zaplecza technicznego do przetargów."},
        {"id": "c1_energy_caveat", "prompt": "Jakie zastrzeżenie zgłosili krytycy regionalnego biura?", "options": ("Możliwe wydłużenie harmonogramu bez jasnych terminów", "Całkowity brak oszczędności w długim okresie", "Konieczność rezygnacji z modernizacji budynków"), "answer": "Możliwe wydłużenie harmonogramu bez jasnych terminów", "explanation": "Krytycy ostrzegli przed wydłużeniem harmonogramu bez przejrzystych terminów rozpatrywania wniosków."},
    ),
}

LISTENING_C2 = {
    "title": "Panel o odpowiedzialności redakcyjnej i źródłach", "level": "C2",
    "lines": (
        "Uczestnicy panelu zgodzili się, że presja natychmiastowej publikacji coraz częściej zaciera granicę między zweryfikowaną informacją a wstępną hipotezą.",
        "Redaktorka naczelna zaznaczyła, iż rzetelność nie polega na pozornym symetryzmie, lecz na jawnym ujawnianiu metodologii oraz skali niepewności danych.",
        "Z kolei medioznawca zauważył, że skrótowe nagłówki w mediach społecznościowych potrafią zniekształcić nawet starannie wyważony artykuł analityczny.",
        "W ostatecznym rozrachunku paneliści rekomendowali stałą praktykę oznaczania korekt oraz rozdzielania komentarza redakcyjnego od depeszy faktograficznej.",
    ),
    "questions": (
        {"id": "c2_ethics_rigor", "prompt": "Jak redaktorka naczelna definiuje rzetelność dziennikarską?", "options": ("Jawne ujawnianie metodologii i skali niepewności danych zamiast pozornego symetryzmu", "Publikowanie każdej hipotezy w czasie rzeczywistym", "Rezygnacja z publikacji komentarzy analitycznych"), "answer": "Jawne ujawnianie metodologii i skali niepewności danych zamiast pozornego symetryzmu", "explanation": "Redaktorka przeciwstawia pozorny symetryzm jawności metodologii i skali niepewności."},
        {"id": "c2_ethics_recommendation", "prompt": "Jaką wspólną praktykę rekomendowali paneliści?", "options": ("Wyraźne oznaczanie korekt i oddzielanie komentarza od relacji faktograficznej", "Zakaz używania nagłówków w mediach społecznościowych", "Skrócenie wszystkich artykułów analitycznych do depesz"), "answer": "Wyraźne oznaczanie korekt i oddzielanie komentarza od relacji faktograficznej", "explanation": "Paneliści zalecili jawne oznaczanie korekt oraz rozdzielenie komentarza od faktów."},
    ),
}

EXTRA_LISTENING_EXERCISES = (
    ("a1-bakery-order", LISTENING_A1_EXTRA),
    ("a2-dentist-reschedule", LISTENING_A2_EXTRA),
    ("b1-library-membership", LISTENING_B1_EXTRA),
    ("b2-urban-trees-consultation", LISTENING_B2_EXTRA),
    ("c1-energy-transition-debate", LISTENING_C1),
    ("c2-editorial-ethics-panel", LISTENING_C2),
)


def build_native_listening() -> list[dict]:
    exercises = [_word_exercise()]
    exercises.extend(_speech_exercise(identifier, content) for identifier, content in (
        ("travel-dialogue", LISTENING_DIALOGUE), ("neighbourhood-message", LISTENING_B1),
        ("hybrid-work-message", LISTENING_B2),
        *EXTRA_LISTENING_EXERCISES,
    ))
    return exercises


def evaluate_native_listening_answer(exercise_id: str, question_id: str, selected_index: int) -> dict:
    exercise = _exercise(exercise_id)
    if exercise is None:
        raise NativeListeningError("exercise_not_found")
    question = next((item for item in exercise.questions if item["id"] == question_id), None)
    if question is None:
        raise NativeListeningError("question_not_found")
    if isinstance(selected_index, bool) or not isinstance(selected_index, int) or not 0 <= selected_index < len(question["options"]):
        raise NativeListeningError("invalid_selected_index")
    correct_index = question["options"].index(question["answer"])
    return {"question_id": question_id, "correct": selected_index == correct_index, "correct_index": correct_index, "explanation": question["explanation"]}


def _exercise(exercise_id: str) -> NativeListeningExercise | None:
    if exercise_id == "sound-words":
        return NativeListeningExercise(
            exercise_id, "Rozpoznaj słowa", "A1", "audio_files",
            tuple({"id": item["id"], "transcript": item["answer"], "audio_path": f"/static/{item['audio']}"} for item in LISTENING_ITEMS),
            tuple({"id": item["id"], "prompt": "Które słowo słyszysz?", **item} for item in LISTENING_ITEMS),
        )
    mapping = {
        "travel-dialogue": LISTENING_DIALOGUE,
        "neighbourhood-message": LISTENING_B1,
        "hybrid-work-message": LISTENING_B2,
        **dict(EXTRA_LISTENING_EXERCISES),
    }
    content = mapping.get(exercise_id)
    if content is None:
        return None
    media = _piper_media_urls(exercise_id, content["lines"])
    fragments = []
    for index, line in enumerate(content["lines"]):
        frag = {"id": str(index), "transcript": line}
        frag_url = media.get(f"fragment-{index}")
        if frag_url:
            frag["audio_path"] = frag_url
        fragments.append(frag)
    return NativeListeningExercise(
        exercise_id,
        content["title"],
        content["level"],
        "device_tts",
        tuple(fragments),
        content["questions"],
        media=media or None,
    )


def _word_exercise() -> dict:
    return _public_exercise(_exercise("sound-words"))


def _speech_exercise(identifier: str, _content: dict) -> dict:
    return _public_exercise(_exercise(identifier))


def _public_exercise(exercise: NativeListeningExercise) -> dict:
    payload = {
        "id": exercise.id, "title": exercise.title, "level": exercise.level,
        "delivery": exercise.delivery, "transcript": " ".join(item["transcript"] for item in exercise.fragments),
        "fragments": list(exercise.fragments),
        "questions": [{"id": item["id"], "prompt": item["prompt"], "options": list(item["options"])} for item in exercise.questions],
    }
    if exercise.media:
        payload["media"] = dict(exercise.media)
    return payload
