"""Small multilingual vocabulary inventory. Deck keys describe one level and topic.

Each row contains Polish, Spanish, Italian, Russian, English, and a Polish
definition to use when both the study and interface language are Polish.
"""

COURSE_COLUMNS = {"pl": 0, "es": 1, "it-pilot": 2}
COURSE_LOCALES = {"pl": "pl", "es": "es", "it-pilot": "it"}
COURSE_NAMES = {
    "pl": ("Польский", "Polski", "Polish"),
    "es": ("Испанский", "Hiszpański", "Spanish"),
    "it-pilot": ("Итальянский", "Włoski", "Italian"),
}
DECKS = {
    "a1": {
        "home": (("Быт и дом", "Dom i życie codzienne", "Home and daily life"), (
            ("stół", "la mesa", "il tavolo", "стол", "table", "Mebel z blatem, przy którym można jeść."),
            ("krzesło", "la silla", "la sedia", "стул", "chair", "Mebel do siedzenia dla jednej osoby, z oparciem."),
            ("łóżko", "la cama", "il letto", "кровать", "bed", "Mebel, w którym śpisz."),
            ("drzwi", "la puerta", "la porta", "дверь", "door", "Zamykają wejście do pokoju albo domu."),
            ("okno", "la ventana", "la finestra", "окно", "window", "Ma szybę i wpuszcza światło do pokoju."),
            ("klucz", "la llave", "la chiave", "ключ", "key", "Otwierasz nim zamek w drzwiach."),
            ("kubek", "la taza", "la tazza", "кружка", "mug", "Naczynie z uchem, z którego pijesz herbatę."),
            ("talerz", "el plato", "il piatto", "тарелка", "plate", "Płaskie naczynie, na które nakładasz jedzenie."),
            ("łyżka", "la cuchara", "il cucchiaio", "ложка", "spoon", "Jesz nią zupę."),
            ("sól", "la sal", "il sale", "соль", "salt", "Biała przyprawa o słonym smaku."),
        )),
        "work": (("Работа", "Praca", "Work"), (
            ("biuro", "la oficina", "l’ufficio", "офис", "office", "Miejsce pracy z biurkami i komputerami."),
            ("biurko", "el escritorio", "la scrivania", "письменный стол", "desk", "Stół do pisania lub pracy przy komputerze."),
            ("komputer", "la computadora", "il computer", "компьютер", "computer", "Urządzenie z ekranem i klawiaturą."),
            ("telefon", "el teléfono", "il telefono", "телефон", "phone", "Urządzenie, przez które dzwonisz."),
            ("długopis", "el bolígrafo", "la penna", "ручка", "pen", "Piszesz nim na papierze."),
            ("papier", "el papel", "la carta", "бумага", "paper", "Materiał, na którym piszesz lub drukujesz."),
            ("szef", "el jefe", "il capo", "начальник", "boss", "Osoba, która kieruje zespołem."),
            ("klient", "el cliente", "il cliente", "клиент", "customer", "Osoba, która kupuje produkt lub usługę."),
            ("spotkanie", "la reunión", "la riunione", "рабочая встреча", "meeting", "Rozmowa kilku osób w ustalonym czasie."),
            ("przerwa", "la pausa", "la pausa", "перерыв", "break", "Krótki czas odpoczynku między zadaniami."),
        )),
        "food": (("Еда и напитки", "Jedzenie i napoje", "Food and drinks"), (
            ("woda", "el agua", "l’acqua", "вода", "water", "Przezroczysty płyn, który pijesz, kiedy chce ci się pić."),
            ("chleb", "el pan", "il pane", "хлеб", "bread", "Pieczywo, które kroisz na kromki."),
            ("mleko", "la leche", "il latte", "молоко", "milk", "Biały napój, który możesz dodać do kawy."),
            ("ser", "el queso", "il formaggio", "сыр", "cheese", "Produkt z mleka, który możesz położyć na kanapce."),
            ("jabłko", "la manzana", "la mela", "яблоко", "apple", "Okrągły owoc, który może być czerwony, zielony lub żółty i rośnie na jabłoni."),
            ("jajko", "el huevo", "l’uovo", "яйцо", "egg", "Kura je znosi; możesz je ugotować lub usmażyć."),
            ("ryż", "el arroz", "il riso", "рис", "rice", "Drobne ziarna, które gotujesz i jesz na przykład z warzywami."),
            ("zupa", "la sopa", "la zuppa", "суп", "soup", "Płynne danie, które zwykle jesz łyżką."),
            ("kawa", "el café", "il caffè", "кофе", "coffee", "Ciemny napój z palonych ziaren, często pity rano."),
            ("herbata", "el té", "il tè", "чай", "tea", "Napój, który robisz, zalewając suszone liście gorącą wodą."),
        )),
    },
    "a2": {
        "shopping": (("Покупки и возврат", "Zakupy i zwroty", "Shopping and returns"), (
            ("paragon", "el recibo", "lo scontrino", "чек о покупке", "receipt", "Dowód zakupu, który dostajesz przy kasie."),
            ("zniżka", "el descuento", "lo sconto", "скидка", "discount", "Obniżka ceny w porównaniu ze zwykłą ceną."),
            ("gotówka", "el efectivo", "i contanti", "наличные", "cash", "Monety i banknoty."),
            ("reszta", "el cambio", "il resto", "сдача", "change (money)", "Pieniądze, które kasjer oddaje po zapłacie gotówką."),
            ("zwrot", "la devolución", "il reso", "возврат товара", "return (of goods)", "Oddanie kupionej rzeczy do sklepu."),
            ("wymiana na inny rozmiar", "el cambio de talla", "il cambio di taglia", "обмен на другой размер", "exchange for a different size", "Oddanie ubrania i wzięcie takiego samego w innym rozmiarze."),
            ("rozmiar", "la talla", "la taglia", "размер одежды", "clothing size", "Na metce ubrania może to być np. S, M lub L."),
            ("przymierzalnia", "el probador", "il camerino", "примерочная", "fitting room", "Miejsce w sklepie, gdzie można przymierzyć ubranie."),
            ("kolejka", "la cola", "la fila", "очередь", "queue", "Ludzie stoją w niej i czekają na swoją kolej."),
            ("koszyk", "la cesta", "il cestino della spesa", "корзина для покупок", "shopping basket", "Wkładasz do niego produkty podczas zakupów."),
        )),
        "transport": (("Транспорт и поездки", "Transport i podróże", "Transport and travel"), (
            ("peron", "el andén", "la banchina", "платформа", "platform", "Miejsce, przy którym zatrzymuje się pociąg."),
            ("tor", "la vía", "il binario", "железнодорожный путь", "railway track", "Szyny, po których jedzie pociąg."),
            ("przesiadka", "el transbordo", "il cambio", "пересадка", "transfer", "Wysiadasz z jednego pojazdu i wsiadasz do drugiego."),
            ("opóźnienie", "el retraso", "il ritardo", "задержка", "delay", "Pociąg lub autobus przyjeżdża później, niż powinien."),
            ("odjazd", "la salida", "la partenza", "отправление", "departure", "Moment, w którym pojazd rusza w trasę."),
            ("przyjazd", "la llegada", "l’arrivo", "прибытие", "arrival", "Moment, w którym pojazd dociera do celu."),
            ("kasa biletowa", "la taquilla", "la biglietteria", "билетная касса", "ticket office", "Miejsce na dworcu, gdzie kupujesz bilet."),
            ("rozkład jazdy", "el horario", "l’orario", "расписание движения", "timetable", "Lista godzin odjazdów i przyjazdów."),
            ("bagaż", "el equipaje", "il bagaglio", "багаж", "luggage", "Torby i walizki zabierane w podróż."),
            ("przystanek", "la parada", "la fermata", "остановка", "stop", "Miejsce, gdzie możesz wsiąść do autobusu lub tramwaju."),
        )),
        "pharmacy": (("В аптеке", "W aptece", "At the pharmacy"), (
            ("apteka", "la farmacia", "la farmacia", "аптека", "pharmacy", "Sklep, w którym kupujesz leki."),
            ("recepta", "la receta médica", "la ricetta medica", "рецепт от врача", "prescription", "Dokument od lekarza potrzebny do kupienia niektórych leków."),
            ("tabletka", "la pastilla", "la compressa", "таблетка", "tablet (medicine)", "Mała, twarda porcja leku do połknięcia."),
            ("syrop na kaszel", "el jarabe para la tos", "lo sciroppo per la tosse", "сироп от кашля", "cough syrup", "Gęsty płyn stosowany, kiedy kaszlesz."),
            ("maść", "la pomada", "la pomata", "мазь", "ointment", "Gęsty lek, który nakładasz na skórę."),
            ("plaster", "la tirita", "il cerotto", "лейкопластырь", "adhesive bandage", "Mały opatrunek, który przyklejasz na drobne skaleczenie."),
            ("termometr", "el termómetro", "il termometro", "термометр", "thermometer", "Urządzenie do mierzenia temperatury."),
            ("gorączka", "la fiebre", "la febbre", "повышенная температура", "fever", "Stan, w którym temperatura ciała jest wyższa niż normalnie."),
            ("krople do oczu", "las gotas para los ojos", "il collirio", "глазные капли", "eye drops", "Płyn, który wkraplasz do oczu."),
            ("ulotka", "el prospecto", "il foglietto illustrativo", "инструкция к лекарству", "medicine leaflet", "Kartka w opakowaniu leku z informacjami o jego stosowaniu."),
        )),
    },
    "b1": {
        "renting": (("Аренда жилья", "Wynajem mieszkania", "Renting a home"), (
            ("umowa najmu", "el contrato de alquiler", "il contratto di locazione", "договор аренды", "rental agreement", "Dokument określający warunki wynajęcia mieszkania."),
            ("kaucja", "la fianza", "il deposito cauzionale", "залог за жильё", "security deposit", "Kwota wpłacana na początku najmu jako zabezpieczenie."),
            ("opłaty za media", "los gastos de suministros", "le spese per le utenze", "платежи за коммунальные услуги", "utility charges", "Opłaty na przykład za wodę, prąd lub gaz."),
            ("okres wypowiedzenia", "el plazo de preaviso", "il periodo di preavviso", "срок уведомления о расторжении", "notice period", "Czas od zgłoszenia zakończenia umowy do dnia, w którym przestaje ona obowiązywać."),
            ("najemca", "el inquilino", "l’inquilino", "арендатор", "tenant", "Osoba, która płaci za prawo do mieszkania w cudzym lokalu."),
            ("właściciel mieszkania", "el propietario de la vivienda", "il proprietario dell’appartamento", "владелец квартиры", "owner of the apartment", "Osoba, do której należy mieszkanie."),
            ("usterka", "la avería", "il guasto", "неисправность", "fault", "Problem techniczny, który sprawia, że coś nie działa tak, jak powinno."),
            ("licznik prądu", "el contador de luz", "il contatore dell’elettricità", "электросчётчик", "electricity meter", "Urządzenie, które mierzy zużycie energii elektrycznej."),
            ("podwyżka czynszu", "la subida del alquiler", "l’aumento dell’affitto", "повышение арендной платы", "rent increase", "Zmiana, po której regularna opłata za wynajem jest wyższa."),
            ("oddać klucze", "devolver las llaves", "restituire le chiavi", "вернуть ключи", "return the keys", "Zwrócić właścicielowi to, czym otwiera się mieszkanie."),
        )),
        "work-planning": (("Рабочие задачи и сроки", "Zadania i terminy w pracy", "Work tasks and deadlines"), (
            ("termin wykonania", "la fecha límite", "la scadenza", "крайний срок", "deadline", "Najpóźniejszy dzień, do którego trzeba wykonać zadanie."),
            ("ustalić priorytety", "establecer prioridades", "stabilire le priorità", "расставить приоритеты", "set priorities", "Zdecydować, które sprawy są najważniejsze i czym zająć się najpierw."),
            ("przełożyć spotkanie", "reprogramar la reunión", "spostare la riunione", "перенести встречу", "reschedule the meeting", "Zmienić godzinę lub datę zaplanowanej rozmowy."),
            ("przydzielić zadanie", "asignar una tarea", "assegnare un compito", "назначить задачу", "assign a task", "Wskazać osobę, która ma wykonać określoną pracę."),
            ("zrobić postępy", "avanzar en el trabajo", "fare progressi", "продвинуться в работе", "make progress", "Zbliżyć się do celu dzięki wykonanej pracy."),
            ("oszacować koszty", "estimar los costes", "stimare i costi", "оценить расходы", "estimate the costs", "Obliczyć w przybliżeniu, ile coś będzie kosztować."),
            ("podzielić obowiązki", "repartir las responsabilidades", "suddividere le responsabilità", "распределить обязанности", "divide up responsibilities", "Ustalić, za co odpowiada każda osoba w zespole."),
            ("informacja zwrotna", "los comentarios sobre el trabajo", "il riscontro sul lavoro", "обратная связь по работе", "feedback on the work", "Opinia o tym, co zrobiono dobrze i co można poprawić."),
            ("zastąpić kolegę z pracy", "sustituir a un compañero de trabajo", "sostituire un collega", "подменить коллегу", "cover for a colleague", "Wykonać pracę za inną osobę z zespołu, kiedy jej nie ma."),
            ("być na bieżąco", "estar al día", "essere al corrente", "быть в курсе", "be up to date", "Znać aktualną sytuację i najnowsze informacje."),
        )),
    },
}

LEVELS = tuple(level.upper() for level in DECKS)
