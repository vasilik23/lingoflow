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
LEVELS = ("A1", "A2")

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
    },
}
