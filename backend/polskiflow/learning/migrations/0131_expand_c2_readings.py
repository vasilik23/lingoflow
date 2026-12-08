"""Expand all 10 Polish C2 reading texts to rich 6-paragraph CEFR C2 passages (210+ words)."""
from django.db import migrations

EXPANDED_C2_PARAGRAPHS = {
  "c21-tekst": [
    "Podczas posiedzenia komisji przewodnicząca powiedziała, że projekt „nie jest pozbawiony zalet”. Część słuchaczy uznała to za ostrożną pochwałę, inni — za elegancki sposób okazania rezerwy. Sama warstwa dosłowna nie rozstrzygała sporu.",
    "Językoznawczyni zaproponowała więc rozdzielenie trzech poziomów. Zdanie stwierdzało istnienie zalet, presuponowało wspólną znajomość projektu, a przez nietypowo powściągliwą formę mogło implikować, że zastrzeżenia przeważają nad aprobatą.",
    "Nagranie ujawniło dodatkowy szczegół: chwilę wcześniej rozmówcy dyskutowali o wysokich kosztach. Ten kontekst wzmacniał krytyczne odczytanie, lecz nadal go nie dowodził. Badaczka zaznaczyła różnicę między wnioskiem dobrze uzasadnionym a jedyną możliwą interpretacją.",
    "W protokole zapisano zatem, że przewodnicząca dostrzegła zalety projektu, a jej ogólna ocena pozostała niejednoznaczna. Nie przypisano jej ani poparcia, ani sprzeciwu. Dopiero prośba o doprecyzowanie mogłaby zamknąć pole interpretacji.",
    "Przykład pokazał, że zaawansowana kompetencja nie polega na odgadywaniu ukrytej prawdy. Polega raczej na ważeniu sygnałów, nazywaniu stopnia pewności i powstrzymaniu się od twierdzenia mocniejszego niż dostępne dane.",
    "W dyskusjach instytucjonalnych tego rodzaju eufemizmy pełnią też funkcję proceduralną: pozwalają zasygnalizować dystans bez zamykania drogi do późniejszego kompromisu ani podważania autorytetu rozmówców. Dlatego uczestnicy komisji często wracają do dosłownego brzmienia protokołu dopiero wtedy, gdy trzeba rozliczyć odpowiedzialność za podjętą decyzję. Świadoma lektura wymaga wówczas precyzyjnego rozróżnienia między tym, co zostało powiedziane wprost podczas obrad, a tym, co dopowiedziano wyłącznie w kuluarach i komentarzach po posiedzeniu."
  ],
  "c22-tekst": [
    "Zespół rzeczniczki przygotował wystąpienie o ograniczeniu ruchu w centrum. Pierwsza wersja zaczynała się od alarmujących danych, po których natychmiast padało pytanie retoryczne: „Czy naprawdę stać nas na bezczynność?”. Tekst był dynamiczny, lecz dzielił odbiorców na zwolenników działania i rzekomych obrońców chaosu.",
    "Redaktorka rozpoznała w tej konstrukcji pozorny dylemat. Zaproponowała odwrócenie perspektywy: zamiast przeciwstawiać działanie bezczynności, należało porównać trzy warianty zmian, ich koszty i skutki dla różnych grup mieszkańców.",
    "Nowa wersja zachowała rytm dzięki paralelizmowi: „sprawdźmy dane, sprawdźmy koszty, sprawdźmy konsekwencje”. Potem wyprzedzała kontrargument przedsiębiorców, przyznając, że reorganizacja dostaw będzie kosztowna, i wskazując fundusz przejściowy jako częściową odpowiedź.",
    "Najważniejsza zmiana dotyczyła puenty. Zamiast hasła o odwadze pojawił się wniosek o półrocznym pilotażu z publicznymi kryteriami oceny. Retoryczny punkt ciężkości przesunął się z moralnej presji na możliwość wspólnego sprawdzenia rozwiązania.",
    "Wystąpienie stało się mniej widowiskowe, ale bardziej odporne na krytykę. Rzeczniczka nie zrezygnowała z perswazji: użyła kompozycji, gradacji i antytezy. Podporządkowała je jednak uczciwości argumentacyjnej, dzięki czemu odbiorcy mogli ocenić nie tylko siłę słów, lecz także jakość racji.",
    "Doświadczenie pokazało ponadto, że wiarygodność retoryczna buduje się nie tylko w samym przemówieniu, lecz także w sposobie odpowiadania na pytania z sali. Kiedy rzeczniczka przyznała, jakie wskaźniki mogą po pół roku skłonić miasto do korekty kursu, część krytyków przestała traktować projekt jak ideologiczny spór. Otwarte określenie warunków porażki wzmocniło autorytet wypowiedzi znacznie skuteczniej niż najbardziej efektowna figura stylistyczna."
  ],
  "c23-tekst": [
    "W debacie o automatyzacji bibliotek Marta twierdziła, że system rekomendacji skróci czas poszukiwania książek. Paweł odpowiedział, że jej zdaniem bibliotekarze są zbędni. Marta zaprotestowała: mówiła o wsparciu jednej czynności, nie o zastąpieniu zawodu.",
    "Moderator zatrzymał rozmowę i poprosił Pawła o uczciwą rekonstrukcję stanowiska. Paweł przyznał, że główną tezą jest poprawa dostępności katalogu, a nie redukcja zatrudnienia. Wzmocnił nawet argument Marty, dodając, że narzędzie może pomagać osobom z ograniczoną mobilnością.",
    "Dopiero potem wskazał punkt sporny. Dane z pilotażu pokazywały krótsze wyszukiwanie, ale nie mierzyły jakości wyboru ani ochrony prywatności. Paweł przyjął pierwszą przesłankę, zakwestionował natomiast przejście od szybkości do ogólnej poprawy usługi.",
    "Marta częściowo przyznała mu rację. Zawęziła konkluzję do kontynuacji pilotażu i zaproponowała niezależny audyt rekomendacji. Nie porzuciła swojego stanowiska, lecz oddzieliła to, co już wykazano, od tego, co nadal wymaga dowodu.",
    "Debata nie zakończyła się pełną zgodą, ale stała się użyteczna. Uczestnicy przestali walczyć z uproszczonymi obrazami cudzych poglądów. Zakres sporu zmalał, a ciężar dowodu został przypisany konkretnym tezom, dzięki czemu możliwy stał się następny krok badania.",
    "Taki model polemiki wymaga od obu stron większej dyscypliny niż zwykła wymiana ripost, ponieważ nie nagradza szybkiego zwycięstwa przed publicznością. Zmusza jednak do ujawnienia ukrytych założeń i precyzyjnego oddzielenia sporu o fakty od sporu o wartości. W dłuższej perspektywie tylko taka dyscyplina chroni instytucje publiczne przed pozornymi debatami, w których głośniejsze hasło zastępuje rzetelną ocenę skutków wdrożenia."
  ],
  "c24-tekst": [
    "Redaktorka otrzymała esej o miejskich ogrodach. Autor zebrał wartościowe dane, lecz pierwszy akapit zawierał historię projektu, metodologię, trzy zastrzeżenia i końcowy wniosek. Każde zdanie było poprawne, a mimo to czytelnik nie wiedział, dokąd prowadzi tekst.",
    "Zamiast od razu wygładzać styl, redaktorka sporządziła mapę wywodu. Odkryła, że najważniejsza teza pojawia się dopiero na końcu: ogrody poprawiają lokalną retencję wody, ale ich efekt zależy od jakości gleby. Przeniosła tę myśl na początek i podporządkowała jej kolejne akapity.",
    "Następnie rozluźniła składnię. Konstrukcję «dokonanie przeprowadzenia pomiarów» zastąpiła zdaniem «zespół przeprowadził pomiary». Usunęła dwa powtórzenia, połączyła sąsiednie przykłady i ujednoliciła naukowy rejestr, nie kasując obrazowej metafory miasta jako gąbki.",
    "Każdą większą ingerencję opatrzyła komentarzem. Wyjaśniła, że przesunięcie akapitu eksponuje związek danych z tezą, a skrót nie usuwa zastrzeżenia, tylko zapobiega redundancji. Autor odrzucił jedną propozycję, ponieważ zmieniała stopień pewności jego wniosku.",
    "Ostateczna wersja była krótsza, lecz nie uboższa. Zachowała głos autora i wszystkie istotne ograniczenia, a jednocześnie prowadziła czytelnika od tezy przez dowody do konsekwencji. Redakcja okazała się nie kosmetyką, ale świadomym projektowaniem drogi odbiorcy przez tekst.",
    "Dla początkujących autorów taka współpraca bywa zaskoczeniem, gdyż uświadamia, że najtrudniejsze decyzje redakcyjne zapadają jeszcze przed korektą interpunkcji. Kiedy struktura wywodu staje się przejrzysta, wiele pozornie skomplikowanych zdań można zapisać prościej bez utraty naukowej precyzji. Dobry redaktor nie narzuca zatem własnego manieryzmu, lecz pomaga tekstowi osiągnąć klarowność, którą autor sam próbował wydobyć z nadmiaru materiału."
  ],
  "c25-tekst": [
    "Fundacja opublikowała obszerny raport o nocnym oświetleniu miasta. Autorzy stwierdzili spadek zużycia energii po wymianie lamp, lecz zastrzegli, że nie badali wpływu światła na owady. Redakcja lokalnego radia miała zamienić raport w trzyminutową audycję.",
    "Pierwszy scenariusz brzmiał atrakcyjnie: «Nowe lampy rozwiązują miejski problem energii». Usuwał jednak warunek porównania i zamieniał częściowy wynik w całościowy sukces. Producentka wypisała więc inwarianty: zakres badania, zaobserwowany spadek, okres pomiaru oraz brak danych ekologicznych.",
    "W audycji liczby skondensowano do dwóch najważniejszych wartości. Termin techniczny wyjaśniono krótkim porównaniem, a tabelę zastąpiła wypowiedź badaczki. Zastrzeżenie o owadach przesunięto bliżej głównego wniosku, aby słuchacz nie odebrał go jako drobnego dodatku.",
    "Zmienił się też punkt widzenia. Raport prowadził czytelnika przez metodę, natomiast radio zaczynało od nocnego spaceru mieszkanki. Ta scena pełniła funkcję wejścia w temat, lecz producentka zaznaczyła, że jest rekonstrukcją, a nie dowodem naukowym.",
    "Gotowy materiał różnił się rytmem, językiem i kompozycją od raportu. Zachował jednak hierarchię faktów oraz stopień pewności autorów. Transformacja nie była skrótem mechanicznym: wymagała rozpoznania funkcji każdego elementu i znalezienia dla niej uczciwego odpowiednika w nowym gatunku.",
    "Po emisji redakcja zestawiła komentarze słuchaczy z pierwotnym dokumentem fundacji, aby sprawdzić, czy skrót nie zniekształcił proporcji problemu. Okazało się, że odbiorcy zapamiętali zarówno skalę oszczędności, jak i brak danych o owadach, co potwierdziło skuteczność przyjętej hierarchii informacji. Międzygatunkowy przekład spełnił swoją rolę właśnie dlatego, że zamiast ukrywać ograniczenia badania, włączył je w naturalny rytm opowieści radiowej."
  ],
  "c26-tekst": [
    "W małej galerii pokazano instalację złożoną z pustego stołu, pękniętego lustra i nagrania kroków. Kuratorka opisała ją jako rozmowę z tradycją rodzinnego portretu. Część publiczności widziała przede wszystkim opowieść o emigracji, inni — krytykę pamięci tworzonej przez muzea.",
    "Pierwsze odczytanie wspierał rytm nagrania: kroki oddalały się, gdy na lustrze pojawiało się światło. Pusty stół przywoływał nieobecnych, a podpis artystki wspominał o przeprowadzce jej rodziny. Interpretacja emigracyjna łączyła więc formę, biografię i powtarzalny motyw.",
    "Drugie odczytanie zwracało uwagę na sposób ekspozycji. Lustro odbijało etykiety muzealne zamiast twarzy widza, a stół stał za barierą typową dla cennych zabytków. Instalacja mogła pytać, kto decyduje, które ślady codzienności stają się oficjalnym dziedzictwem.",
    "Kuratorka nie rozstrzygnęła sporu. Zaznaczyła, że wypowiedzi artystki wspierają temat migracji, lecz efekt muzealnej aranżacji wykracza poza deklarowaną intencję. Obie interpretacje wyjaśniały inne elementy i mogły się uzupełniać, dopóki nie ignorowały niewygodnych szczegółów.",
    "Rozmowa pokazała, że kontekst nie jest kluczem otwierającym jedno poprawne znaczenie. Ogranicza dowolność, dostarcza przesłanek i ujawnia anachronizmy, ale dzieło działa również w nowych horyzontach oczekiwań. Odpowiedzialna interpretacja pozostaje mocną, lecz rewizowalną hipotezą.",
    "W późniejszym katalogu wystawy kuratorka zestawiła oba głosy obok siebie, pokazując, jak zmienia się znaczenie obiektu wraz z ramą instytucjonalną. Ten sam pęknięty kadr inaczej przemawia w prywatnym albumie, a inaczej pod muzealnym reflektorem z tabliczką inwentarzową. Dzięki temu widzowie wynieśli z galerii nie gotową etykietę, lecz narzędzie uważnego patrzenia, które pozwala zauważać napięcie między pamięcią osobistą a oficjalną narracją."
  ],
  "c27-tekst": [
    "W szpitalu spotkali się lekarze, informatycy i przedstawicielki pacjentów, aby omówić system przypominający o badaniach. Lekarze mówili o czułości modelu, pacjenci o liczbie fałszywych alarmów, a informatycy o progu klasyfikacji. Wszyscy używali słowa „bezpieczeństwo”, lecz nadawali mu inny zakres.",
    "Mediatorka zaczęła od uzgodnienia definicji. Poprosiła lekarzy, by przełożyli czułość na praktyczny przykład: ilu chorych system może przeoczyć. Następnie wyjaśniła, że niższy próg zmniejsza to ryzyko, ale zwiększa liczbę powiadomień kierowanych do zdrowych osób.",
    "Przedstawicielka pacjentów potwierdziła parafrazę, lecz dodała, że częste alarmy mogą osłabić zaufanie. Informatycy wskazali warunek brzegowy: wyniki pilotażu dotyczą jednej poradni i nie powinny być automatycznie przenoszone na cały region. Mediatorka zapisała oba ograniczenia bez ich wartościowania.",
    "Wspólnym mianownikiem okazało się wykrycie możliwie wielu przypadków bez przeciążania pacjentów. Powstały dwa warianty: ostrożny pilotaż z częstą kontrolą oraz szersze wdrożenie z możliwością wyłączenia części komunikatów. Przy każdym zapisano korzyści, ryzyka i dane potrzebne do oceny.",
    "Spotkanie nie zakończyło się wyborem. Strony uzgodniły jednak język, kryteria i termin dostarczenia nowych danych. Mediatorka nie rozstrzygnęła za ekspertów ani pacjentów; przekształciła asymetrię wiedzy w wspólną mapę decyzji, na której różnice stały się zrozumiałe i możliwe do negocjowania.",
    "Kluczową wartością tej sesji okazało się udokumentowanie miejsc, w których wiedza medyczna, statystyczna i doświadczenie pacjentów nie dają się sprowadzić do jednego wskaźnika. Zapisanie spornych definicji w jednym dokumencie roboczym uchroniło zespół przed powtarzaniem tych samych nieporozumień przy kolejnych aktualizacjach systemu. Ekspercka mediacja nie usuwa więc konfliktu interesów, lecz sprawia, że późniejsze decyzje stają się jawne, weryfikowalne i zrozumiałe dla wszystkich stron."
  ],
  "c28-tekst": [
    "Zespół analizował, czy krótkie spacery podczas pracy zdalnej poprawiają koncentrację. Pierwsze badanie eksperymentalne obejmowało czterdzieści osób i wykazało niewielką poprawę w teście uwagi. Drugie, obserwacyjne, śledziło tysiąc pracowników i znalazło podobny związek między przerwami a samooceną produktywności.",
    "Pozorna zbieżność nie oznaczała jednak, że dowody są równoważne. Eksperyment lepiej kontrolował porę dnia, lecz trwał tylko tydzień. Badanie obserwacyjne miało większą próbę, ale osoby wybierające spacery mogły różnić się snem, obciążeniem pracą i motywacją.",
    "Wywiady jakościowe dodały trzeci wymiar. Uczestnicy opisywali nie tylko ruch, lecz także chwilowe odcięcie od komunikatorów. Sugerowało to alternatywny mechanizm: korzyść mogła wynikać z przerwy poznawczej, a nie wyłącznie z aktywności fizycznej.",
    "Badacze zważyli źródła zamiast liczyć je jak głosy. Uznali z umiarkowaną pewnością, że regularne krótkie przerwy sprzyjają subiektywnej koncentracji. Nie przesądzili, czy spacer jest lepszy od spokojnego odpoczynku ani czy efekt utrzymuje się przez wiele miesięcy.",
    "Rekomendacja miała więc formę niskiego ryzyka: pracownicy mogą testować krótkie przerwy i obserwować własny rytm, a organizacje nie powinny przedstawiać spaceru jako obowiązkowej terapii wydajności. Luka badawcza dotyczyła porównania rodzajów przerw oraz długoterminowych skutków w różnych zawodach.",
    "Synteza pokazała również, jak łatwo pojedynczy nagłówek potrafi przekształcić ostrożną korelację w pozornie niepodważalną receptę organizacyjną. Gdy zespół przedstawił zarządowi pełną tabelę ograniczeń metodologicznych, dyskusja przesunęła się z poszukiwania jednej uniwersalnej zasady na projektowanie elastycznych warunków pracy. Rzetelne łączenie badań polega więc nie na wygładzaniu rozbieżności, lecz na uczciwym wskazaniu granic tego, co obecne dowody rzeczywiście uzasadniają."
  ],
  "c29-tekst": [
    "Maja pisała felieton o ciszy w pociągach. Pierwsza wersja była poprawna, lecz każda fraza miała ten sam rytm: teza, przykład, komentarz. Tekst brzmiał jak sprawne sprawozdanie, choć autorka chciała połączyć obserwację z dyskretnym humorem.",
    "W drugim szkicu zaczęła od długiego zdania o rozmowach, stukocie kół i sygnałach telefonów. Potem postawiła dwa słowa: «Nagle cisza». Krótka fraza nie była ozdobą; odtwarzała zmianę, której doświadczyli pasażerowie po wjeździe do tunelu.",
    "Maja usunęła trzy dowcipy, które tłumaczyły własną ironię. Zostawiła scenę z panem ogłaszającym przez telefon, że właśnie korzysta ze strefy ciszy. Komizm wynikał z kontrastu między deklaracją a zachowaniem, więc komentarz autorki stał się zbędny.",
    "Redaktorka zwróciła uwagę na zakończenie. Mocna puenta oskarżała wszystkich podróżnych o egoizm i łamała wcześniejszy ton ciekawości. Maja zastąpiła ją pytaniem, czy cisza jest jeszcze wspólną przestrzenią, czy już usługą zamawianą przez słuchawki.",
    "Felieton nie stał się bardziej «literacki» przez nagromadzenie figur. Stał się bardziej jej: uważny, lekko ironiczny i rytmicznie zmienny. Autorstwo ujawniło się w konsekwencji wyborów oraz w gotowości do usunięcia efektu, który nie służył perspektywie tekstu.",
    "Kiedy tekst ukazał się w weekendowym wydaniu, czytelnicy najczęściej cytowali nie efektowną metaforę, lecz właśnie końcowe pytanie o granice wspólnej przestrzeni. Pokazało to, że wyrazisty styl nie wymaga ciągłego podnoszenia głosu ani demonstracyjnej oryginalności. Autentyczny ton rodzi się wtedy, gdy składnia, selekcja detalu i miara ironii pracują razem na rzecz obserwacji, której odbiorca może zaufać również po zamknięciu gazety."
  ],
  "c210-tekst": [
    "Kamil przygotował projekt o zielonych dachach. Miał stworzyć analizę dla rady miasta, krótką informację dla mieszkańców i pięciominutową obronę decyzji redakcyjnych. W briefie zapisał wspólny cel: wyjaśnić możliwe korzyści bez obiecywania efektów, których lokalne dane jeszcze nie potwierdzają.",
    "Analiza porównywała trzy źródła: eksperyment z innym klimatem, miejskie dane obserwacyjne i wywiady z administratorami budynków. Kamil oddzielił wyniki dotyczące temperatury od opinii o kosztach. Wniosek zawęził do pilotażu, ponieważ żaden materiał nie rozstrzygał długoterminowej opłacalności.",
    "W wersji dla mieszkańców zrezygnował z tabeli, lecz zachował dwie liczby i główne zastrzeżenie. Termin «retencja» wyjaśnił przykładem wody zatrzymanej po ulewie. Nie użył hasła «dachy chłodzą miasto», tylko napisał, że mogą ograniczać nagrzewanie wybranych budynków.",
    "Podczas obrony recenzentka zapytała, dlaczego opis pilotażu pojawia się przed najbardziej efektownym przykładem zagranicznym. Kamil wyjaśnił, że odbiorca najpierw powinien poznać realny zakres decyzji. Po informacji zwrotnej dodał jednak krótkie zdanie łączące przykład z lokalnym pytaniem.",
    "W arkuszu samooceny wskazał mocną hierarchię dowodów i precyzyjną adaptację terminu. Za słabość uznał brak perspektywy osób wynajmujących mieszkania. Projekt zamknął planem kolejnego wywiadu, a nie deklaracją doskonałości. Finalna wersja dokumentowała zarówno rezultat, jak i drogę jego rewizji.",
    "Po zakończeniu obrony Kamil uporządkował jeszcze notatki z pytań komisji i dopisał krótki aneks wyjaśniający, jakie wskaźniki lokalne powinny rozstrzygnąć o rozszerzeniu pilotażu na kolejne dzielnice. Ten krok nadał całemu przedsięwzięciu wymiar praktyczny: projekt przestał być wyłącznie ćwiczeniem akademickim i stał się czytelnym wzorcem komunikacji publicznej. Ostateczna jakość pracy C2 ujawniła się właśnie w umiejętności łączenia rygoru analitycznego z odpowiedzialnością wobec konkretnych odbiorców."
  ]
}

ORIGINAL_C2_PARAGRAPHS = {
  "c21-tekst": [
    "Podczas posiedzenia komisji przewodnicząca powiedziała, że projekt „nie jest pozbawiony zalet”. Część słuchaczy uznała to za ostrożną pochwałę, inni — za elegancki sposób okazania rezerwy. Sama warstwa dosłowna nie rozstrzygała sporu.",
    "Językoznawczyni zaproponowała więc rozdzielenie trzech poziomów. Zdanie stwierdzało istnienie zalet, presuponowało wspólną znajomość projektu, a przez nietypowo powściągliwą formę mogło implikować, że zastrzeżenia przeważają nad aprobatą.",
    "Nagranie ujawniło dodatkowy szczegół: chwilę wcześniej rozmówcy dyskutowali o wysokich kosztach. Ten kontekst wzmacniał krytyczne odczytanie, lecz nadal go nie dowodził. Badaczka zaznaczyła różnicę między wnioskiem dobrze uzasadnionym a jedyną możliwą interpretacją.",
    "W protokole zapisano zatem, że przewodnicząca dostrzegła zalety projektu, a jej ogólna ocena pozostała niejednoznaczna. Nie przypisano jej ani poparcia, ani sprzeciwu. Dopiero prośba o doprecyzowanie mogłaby zamknąć pole interpretacji.",
    "Przykład pokazał, że zaawansowana kompetencja nie polega na odgadywaniu ukrytej prawdy. Polega raczej na ważeniu sygnałów, nazywaniu stopnia pewności i powstrzymaniu się od twierdzenia mocniejszego niż dostępne dane."
  ],
  "c22-tekst": [
    "Zespół rzeczniczki przygotował wystąpienie o ograniczeniu ruchu w centrum. Pierwsza wersja zaczynała się od alarmujących danych, po których natychmiast padało pytanie retoryczne: „Czy naprawdę stać nas na bezczynność?”. Tekst był dynamiczny, lecz dzielił odbiorców na zwolenników działania i rzekomych obrońców chaosu.",
    "Redaktorka rozpoznała w tej konstrukcji pozorny dylemat. Zaproponowała odwrócenie perspektywy: zamiast przeciwstawiać działanie bezczynności, należało porównać trzy warianty zmian, ich koszty i skutki dla różnych grup mieszkańców.",
    "Nowa wersja zachowała rytm dzięki paralelizmowi: „sprawdźmy dane, sprawdźmy koszty, sprawdźmy konsekwencje”. Potem wyprzedzała kontrargument przedsiębiorców, przyznając, że reorganizacja dostaw będzie kosztowna, i wskazując fundusz przejściowy jako częściową odpowiedź.",
    "Najważniejsza zmiana dotyczyła puenty. Zamiast hasła o odwadze pojawił się wniosek o półrocznym pilotażu z publicznymi kryteriami oceny. Retoryczny punkt ciężkości przesunął się z moralnej presji na możliwość wspólnego sprawdzenia rozwiązania.",
    "Wystąpienie stało się mniej widowiskowe, ale bardziej odporne na krytykę. Rzeczniczka nie zrezygnowała z perswazji: użyła kompozycji, gradacji i antytezy. Podporządkowała je jednak uczciwości argumentacyjnej, dzięki czemu odbiorcy mogli ocenić nie tylko siłę słów, lecz także jakość racji."
  ],
  "c23-tekst": [
    "W debacie o automatyzacji bibliotek Marta twierdziła, że system rekomendacji skróci czas poszukiwania książek. Paweł odpowiedział, że jej zdaniem bibliotekarze są zbędni. Marta zaprotestowała: mówiła o wsparciu jednej czynności, nie o zastąpieniu zawodu.",
    "Moderator zatrzymał rozmowę i poprosił Pawła o uczciwą rekonstrukcję stanowiska. Paweł przyznał, że główną tezą jest poprawa dostępności katalogu, a nie redukcja zatrudnienia. Wzmocnił nawet argument Marty, dodając, że narzędzie może pomagać osobom z ograniczoną mobilnością.",
    "Dopiero potem wskazał punkt sporny. Dane z pilotażu pokazywały krótsze wyszukiwanie, ale nie mierzyły jakości wyboru ani ochrony prywatności. Paweł przyjął pierwszą przesłankę, zakwestionował natomiast przejście od szybkości do ogólnej poprawy usługi.",
    "Marta częściowo przyznała mu rację. Zawęziła konkluzję do kontynuacji pilotażu i zaproponowała niezależny audyt rekomendacji. Nie porzuciła swojego stanowiska, lecz oddzieliła to, co już wykazano, od tego, co nadal wymaga dowodu.",
    "Debata nie zakończyła się pełną zgodą, ale stała się użyteczna. Uczestnicy przestali walczyć z uproszczonymi obrazami cudzych poglądów. Zakres sporu zmalał, a ciężar dowodu został przypisany konkretnym tezom, dzięki czemu możliwy stał się następny krok badania."
  ],
  "c24-tekst": [
    "Redaktorka otrzymała esej o miejskich ogrodach. Autor zebrał wartościowe dane, lecz pierwszy akapit zawierał historię projektu, metodologię, trzy zastrzeżenia i końcowy wniosek. Każde zdanie było poprawne, a mimo to czytelnik nie wiedział, dokąd prowadzi tekst.",
    "Zamiast od razu wygładzać styl, redaktorka sporządziła mapę wywodu. Odkryła, że najważniejsza teza pojawia się dopiero na końcu: ogrody poprawiają lokalną retencję wody, ale ich efekt zależy od jakości gleby. Przeniosła tę myśl na początek i podporządkowała jej kolejne akapity.",
    "Następnie rozluźniła składnię. Konstrukcję «dokonanie przeprowadzenia pomiarów» zastąpiła zdaniem «zespół przeprowadził pomiary». Usunęła dwa powtórzenia, połączyła sąsiednie przykłady i ujednoliciła naukowy rejestr, nie kasując obrazowej metafory miasta jako gąbki.",
    "Każdą większą ingerencję opatrzyła komentarzem. Wyjaśniła, że przesunięcie akapitu eksponuje związek danych z tezą, a skrót nie usuwa zastrzeżenia, tylko zapobiega redundancji. Autor odrzucił jedną propozycję, ponieważ zmieniała stopień pewności jego wniosku.",
    "Ostateczna wersja była krótsza, lecz nie uboższa. Zachowała głos autora i wszystkie istotne ograniczenia, a jednocześnie prowadziła czytelnika od tezy przez dowody do konsekwencji. Redakcja okazała się nie kosmetyką, ale świadomym projektowaniem drogi odbiorcy przez tekst."
  ],
  "c25-tekst": [
    "Fundacja opublikowała obszerny raport o nocnym oświetleniu miasta. Autorzy stwierdzili spadek zużycia energii po wymianie lamp, lecz zastrzegli, że nie badali wpływu światła na owady. Redakcja lokalnego radia miała zamienić raport w trzyminutową audycję.",
    "Pierwszy scenariusz brzmiał atrakcyjnie: «Nowe lampy rozwiązują miejski problem energii». Usuwał jednak warunek porównania i zamieniał częściowy wynik w całościowy sukces. Producentka wypisała więc inwarianty: zakres badania, zaobserwowany spadek, okres pomiaru oraz brak danych ekologicznych.",
    "W audycji liczby skondensowano do dwóch najważniejszych wartości. Termin techniczny wyjaśniono krótkim porównaniem, a tabelę zastąpiła wypowiedź badaczki. Zastrzeżenie o owadach przesunięto bliżej głównego wniosku, aby słuchacz nie odebrał go jako drobnego dodatku.",
    "Zmienił się też punkt widzenia. Raport prowadził czytelnika przez metodę, natomiast radio zaczynało od nocnego spaceru mieszkanki. Ta scena pełniła funkcję wejścia w temat, lecz producentka zaznaczyła, że jest rekonstrukcją, a nie dowodem naukowym.",
    "Gotowy materiał różnił się rytmem, językiem i kompozycją od raportu. Zachował jednak hierarchię faktów oraz stopień pewności autorów. Transformacja nie była skrótem mechanicznym: wymagała rozpoznania funkcji każdego elementu i znalezienia dla niej uczciwego odpowiednika w nowym gatunku."
  ],
  "c26-tekst": [
    "W małej galerii pokazano instalację złożoną z pustego stołu, pękniętego lustra i nagrania kroków. Kuratorka opisała ją jako rozmowę z tradycją rodzinnego portretu. Część publiczności widziała przede wszystkim opowieść o emigracji, inni — krytykę pamięci tworzonej przez muzea.",
    "Pierwsze odczytanie wspierał rytm nagrania: kroki oddalały się, gdy na lustrze pojawiało się światło. Pusty stół przywoływał nieobecnych, a podpis artystki wspominał o przeprowadzce jej rodziny. Interpretacja emigracyjna łączyła więc formę, biografię i powtarzalny motyw.",
    "Drugie odczytanie zwracało uwagę na sposób ekspozycji. Lustro odbijało etykiety muzealne zamiast twarzy widza, a stół stał za barierą typową dla cennych zabytków. Instalacja mogła pytać, kto decyduje, które ślady codzienności stają się oficjalnym dziedzictwem.",
    "Kuratorka nie rozstrzygnęła sporu. Zaznaczyła, że wypowiedzi artystki wspierają temat migracji, lecz efekt muzealnej aranżacji wykracza poza deklarowaną intencję. Obie interpretacje wyjaśniały inne elementy i mogły się uzupełniać, dopóki nie ignorowały niewygodnych szczegółów.",
    "Rozmowa pokazała, że kontekst nie jest kluczem otwierającym jedno poprawne znaczenie. Ogranicza dowolność, dostarcza przesłanek i ujawnia anachronizmy, ale dzieło działa również w nowych horyzontach oczekiwań. Odpowiedzialna interpretacja pozostaje mocną, lecz rewizowalną hipotezą."
  ],
  "c27-tekst": [
    "W szpitalu spotkali się lekarze, informatycy i przedstawicielki pacjentów, aby omówić system przypominający o badaniach. Lekarze mówili o czułości modelu, pacjenci o liczbie fałszywych alarmów, a informatycy o progu klasyfikacji. Wszyscy używali słowa „bezpieczeństwo”, lecz nadawali mu inny zakres.",
    "Mediatorka zaczęła od uzgodnienia definicji. Poprosiła lekarzy, by przełożyli czułość na praktyczny przykład: ilu chorych system może przeoczyć. Następnie wyjaśniła, że niższy próg zmniejsza to ryzyko, ale zwiększa liczbę powiadomień kierowanych do zdrowych osób.",
    "Przedstawicielka pacjentów potwierdziła parafrazę, lecz dodała, że częste alarmy mogą osłabić zaufanie. Informatycy wskazali warunek brzegowy: wyniki pilotażu dotyczą jednej poradni i nie powinny być automatycznie przenoszone na cały region. Mediatorka zapisała oba ograniczenia bez ich wartościowania.",
    "Wspólnym mianownikiem okazało się wykrycie możliwie wielu przypadków bez przeciążania pacjentów. Powstały dwa warianty: ostrożny pilotaż z częstą kontrolą oraz szersze wdrożenie z możliwością wyłączenia części komunikatów. Przy każdym zapisano korzyści, ryzyka i dane potrzebne do oceny.",
    "Spotkanie nie zakończyło się wyborem. Strony uzgodniły jednak język, kryteria i termin dostarczenia nowych danych. Mediatorka nie rozstrzygnęła za ekspertów ani pacjentów; przekształciła asymetrię wiedzy w wspólną mapę decyzji, na której różnice stały się zrozumiałe i możliwe do negocjowania."
  ],
  "c28-tekst": [
    "Zespół analizował, czy krótkie spacery podczas pracy zdalnej poprawiają koncentrację. Pierwsze badanie eksperymentalne obejmowało czterdzieści osób i wykazało niewielką poprawę w teście uwagi. Drugie, obserwacyjne, śledziło tysiąc pracowników i znalazło podobny związek między przerwami a samooceną produktywności.",
    "Pozorna zbieżność nie oznaczała jednak, że dowody są równoważne. Eksperyment lepiej kontrolował porę dnia, lecz trwał tylko tydzień. Badanie obserwacyjne miało większą próbę, ale osoby wybierające spacery mogły różnić się snem, obciążeniem pracą i motywacją.",
    "Wywiady jakościowe dodały trzeci wymiar. Uczestnicy opisywali nie tylko ruch, lecz także chwilowe odcięcie od komunikatorów. Sugerowało to alternatywny mechanizm: korzyść mogła wynikać z przerwy poznawczej, a nie wyłącznie z aktywności fizycznej.",
    "Badacze zważyli źródła zamiast liczyć je jak głosy. Uznali z umiarkowaną pewnością, że regularne krótkie przerwy sprzyjają subiektywnej koncentracji. Nie przesądzili, czy spacer jest lepszy od spokojnego odpoczynku ani czy efekt utrzymuje się przez wiele miesięcy.",
    "Rekomendacja miała więc formę niskiego ryzyka: pracownicy mogą testować krótkie przerwy i obserwować własny rytm, a organizacje nie powinny przedstawiać spaceru jako obowiązkowej terapii wydajności. Luka badawcza dotyczyła porównania rodzajów przerw oraz długoterminowych skutków w różnych zawodach."
  ],
  "c29-tekst": [
    "Maja pisała felieton o ciszy w pociągach. Pierwsza wersja była poprawna, lecz każda fraza miała ten sam rytm: teza, przykład, komentarz. Tekst brzmiał jak sprawne sprawozdanie, choć autorka chciała połączyć obserwację z dyskretnym humorem.",
    "W drugim szkicu zaczęła od długiego zdania o rozmowach, stukocie kół i sygnałach telefonów. Potem postawiła dwa słowa: «Nagle cisza». Krótka fraza nie była ozdobą; odtwarzała zmianę, której doświadczyli pasażerowie po wjeździe do tunelu.",
    "Maja usunęła trzy dowcipy, które tłumaczyły własną ironię. Zostawiła scenę z panem ogłaszającym przez telefon, że właśnie korzysta ze strefy ciszy. Komizm wynikał z kontrastu między deklaracją a zachowaniem, więc komentarz autorki stał się zbędny.",
    "Redaktorka zwróciła uwagę na zakończenie. Mocna puenta oskarżała wszystkich podróżnych o egoizm i łamała wcześniejszy ton ciekawości. Maja zastąpiła ją pytaniem, czy cisza jest jeszcze wspólną przestrzenią, czy już usługą zamawianą przez słuchawki.",
    "Felieton nie stał się bardziej «literacki» przez nagromadzenie figur. Stał się bardziej jej: uważny, lekko ironiczny i rytmicznie zmienny. Autorstwo ujawniło się w konsekwencji wyborów oraz w gotowości do usunięcia efektu, który nie służył perspektywie tekstu."
  ],
  "c210-tekst": [
    "Kamil przygotował projekt o zielonych dachach. Miał stworzyć analizę dla rady miasta, krótką informację dla mieszkańców i pięciominutową obronę decyzji redakcyjnych. W briefie zapisał wspólny cel: wyjaśnić możliwe korzyści bez obiecywania efektów, których lokalne dane jeszcze nie potwierdzają.",
    "Analiza porównywała trzy źródła: eksperyment z innym klimatem, miejskie dane obserwacyjne i wywiady z administratorami budynków. Kamil oddzielił wyniki dotyczące temperatury od opinii o kosztach. Wniosek zawęził do pilotażu, ponieważ żaden materiał nie rozstrzygał długoterminowej opłacalności.",
    "W wersji dla mieszkańców zrezygnował z tabeli, lecz zachował dwie liczby i główne zastrzeżenie. Termin «retencja» wyjaśnił przykładem wody zatrzymanej po ulewie. Nie użył hasła «dachy chłodzą miasto», tylko napisał, że mogą ograniczać nagrzewanie wybranych budynków.",
    "Podczas obrony recenzentka zapytała, dlaczego opis pilotażu pojawia się przed najbardziej efektownym przykładem zagranicznym. Kamil wyjaśnił, że odbiorca najpierw powinien poznać realny zakres decyzji. Po informacji zwrotnej dodał jednak krótkie zdanie łączące przykład z lokalnym pytaniem.",
    "W arkuszu samooceny wskazał mocną hierarchię dowodów i precyzyjną adaptację terminu. Za słabość uznał brak perspektywy osób wynajmujących mieszkania. Projekt zamknął planem kolejnego wywiadu, a nie deklaracją doskonałości. Finalna wersja dokumentowała zarówno rezultat, jak i drogę jego rewizji."
  ]
}


def apply_expanded_c2_readings(apps, schema_editor):
    ReadingText = apps.get_model("learning", "ReadingText")
    for text_id, paragraphs in EXPANDED_C2_PARAGRAPHS.items():
        ReadingText.objects.filter(pk=text_id).update(paragraphs=paragraphs)


def revert_expanded_c2_readings(apps, schema_editor):
    ReadingText = apps.get_model("learning", "ReadingText")
    for text_id, paragraphs in ORIGINAL_C2_PARAGRAPHS.items():
        ReadingText.objects.filter(pk=text_id).update(paragraphs=paragraphs)


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0130_a2_everyday_reading"),
    ]

    operations = [
        migrations.RunPython(apply_expanded_c2_readings, revert_expanded_c2_readings),
    ]
