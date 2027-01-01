"""Curated A1-B2 listening dialogues and comprehension checks for ES, EN, IT."""

from __future__ import annotations

LISTENING_COURSES = {
    "es": {
        "lang": "es",
        "speech_lang": "es-ES",
        "dialogue": {
            "level": "A1–A2",
            "title": "En la cafetería y el tren",
            "lines": (
                "Camarero: Buenas tardes, ¿qué desea tomar?",
                "Marta: Hola, quiero un café con leche y una tostada con tomate, por favor.",
                "Camarero: Muy bien. ¿Algo más?",
                "Marta: No, gracias. Tengo un tren a las cinco y cuarto, así que necesito la cuenta pronto.",
                "Camarero: Sin problema, se la traigo ahora mismo.",
            ),
            "questions": (
                {
                    "id": "es-d-1",
                    "prompt": "Что заказала Марта?",
                    "options": ("Кофе с молоком и тост с томатом", "Чай и круассан", "Апельсиновый сок"),
                    "answer": "Кофе с молоком и тост с томатом",
                    "explanation": "Марта сказала: «un café con leche y una tostada con tomate».",
                },
                {
                    "id": "es-d-2",
                    "prompt": "Во сколько у Марты поезд?",
                    "options": ("В 17:15", "В 16:45", "В 18:00"),
                    "answer": "В 17:15",
                    "explanation": "«A las cinco y cuarto» означает 5:15 (17:15).",
                },
            ),
        },
        "b1": {
            "level": "B1",
            "title": "Cambio de horario en el gimnasio",
            "lines": (
                "Aviso del centro deportivo: A partir del próximo lunes, las clases de yoga pasarán de las siete a las siete y media de la tarde.",
                "Este cambio permite ventilar mejor la sala después de la sesión anterior.",
                "Si ya tienes reserva, no hace falta repetirla: tu plaza se mantiene automáticamente.",
                "Para cancelar sin coste, recuerda avisar al menos dos horas antes del inicio.",
            ),
            "questions": (
                {
                    "id": "es-b1-1",
                    "prompt": "На какое время перенесли занятия йогой?",
                    "options": ("На 19:30", "На 19:00", "На 18:30"),
                    "answer": "На 19:30",
                    "explanation": "Занятия перенесли «de las siete a las siete y media de la tarde».",
                },
                {
                    "id": "es-b1-2",
                    "prompt": "Нужно ли заново бронировать место тем, кто уже записался?",
                    "options": ("Нет, бронь сохраняется автоматически", "Да, нужно позвонить на ресепшн", "Да, нужно заплатить заново"),
                    "answer": "Нет, бронь сохраняется автоматически",
                    "explanation": "В объявлении сказано: «no hace falta repetirla: tu plaza se mantiene automáticamente».",
                },
            ),
        },
        "b2": {
            "level": "B2",
            "title": "Debate sobre el transporte público nocturno",
            "lines": (
                "Presentadora: El ayuntamiento analiza ampliar el horario del metro durante las noches de viernes y sábado.",
                "Analista: Según los datos de movilidad, más de cuarenta mil personas regresan a casa después de medianoche los fines de semana.",
                "Sin embargo, los sindicatos advierten de que ampliar el servicio exige contratar más personal de mantenimiento para no reducir la seguridad.",
                "Por ahora, el consistorio propone una prueba piloto de tres meses antes de tomar una decisión definitiva.",
            ),
            "questions": (
                {
                    "id": "es-b2-1",
                    "prompt": "На что обращают внимание профсоюзы?",
                    "options": (
                        "Нужен дополнительный персонал техобслуживания для безопасности",
                        "Пассажиров ночью слишком мало",
                        "Билеты станут слишком дорогими",
                    ),
                    "answer": "Нужен дополнительный персонал техобслуживания для безопасности",
                    "explanation": "Профсоюзы предупреждают: «exige contratar más personal de mantenimiento para no reducir la seguridad».",
                },
                {
                    "id": "es-b2-2",
                    "prompt": "Какой шаг предлагает мэрия на данный момент?",
                    "options": (
                        "Запустить трёхмесячный пилот",
                        "Сразу открыть круглосуточное метро на год",
                        "Закрыть ночные автобусы",
                    ),
                    "answer": "Запустить трёхмесячный пилот",
                    "explanation": "Мэрия предлагает «una prueba piloto de tres meses».",
                },
            ),
        },
    },
    "en": {
        "lang": "en",
        "speech_lang": "en-US",
        "dialogue": {
            "level": "A1–A2",
            "title": "Checking in at the hotel",
            "lines": (
                "Receptionist: Good afternoon! Welcome to River View Hotel. How can I help you?",
                "Guest: Hi, I have a reservation for two nights under the name David Novak.",
                "Receptionist: Let me check. Yes, a double room with breakfast included. Could I see your ID, please?",
                "Guest: Here you go. What time is breakfast served?",
                "Receptionist: From seven to ten in the dining room on the second floor.",
            ),
            "questions": (
                {
                    "id": "en-d-1",
                    "prompt": "На сколько ночей забронирован номер?",
                    "options": ("На две ночи", "На одну ночь", "На три ночи"),
                    "answer": "На две ночи",
                    "explanation": "Гость сказал: «a reservation for two nights».",
                },
                {
                    "id": "en-d-2",
                    "prompt": "Во сколько подают завтрак?",
                    "options": ("С 7:00 до 10:00", "С 6:30 до 9:00", "С 8:00 до 11:00"),
                    "answer": "С 7:00 до 10:00",
                    "explanation": "Администратор ответил: «From seven to ten in the dining room».",
                },
            ),
        },
        "b1": {
            "level": "B1",
            "title": "Library schedule update",
            "lines": (
                "Announcement: Starting next Thursday, the central library will stay open until nine in the evening on weekdays.",
                "The quiet study rooms on the third floor can now be booked online up to seven days in advance.",
                "Please note that printing services will still close at seven thirty.",
                "If you need help setting up an online account, ask at the information desk near the entrance.",
            ),
            "questions": (
                {
                    "id": "en-b1-1",
                    "prompt": "До которого часа будет открыта библиотека по будням?",
                    "options": ("До 21:00", "До 19:30", "До 20:00"),
                    "answer": "До 21:00",
                    "explanation": "В объявлении сказано: «stay open until nine in the evening on weekdays».",
                },
                {
                    "id": "en-b1-2",
                    "prompt": "Что продолжает закрываться в 19:30?",
                    "options": ("Печать документов", "Комнаты тихой работы", "Главный вход"),
                    "answer": "Печать документов",
                    "explanation": "«Printing services will still close at seven thirty».",
                },
            ),
        },
        "b2": {
            "level": "B2",
            "title": "Briefing on flexible work policies",
            "lines": (
                "Host: A recent survey of European employers shows that flexible start times improve retention more than free office perks.",
                "Researcher: Employees value predictability. Knowing they can adjust their schedule around childcare or appointments reduces daily stress.",
                "However, managers point out that teams still need clear core hours so collaboration does not stall across time zones.",
                "As a result, most companies in the study adopted a four-hour shared window between ten and two.",
            ),
            "questions": (
                {
                    "id": "en-b2-1",
                    "prompt": "Что, по данным исследования, сильнее влияет на удержание сотрудников?",
                    "options": (
                        "Гибкое время начала работы",
                        "Бесплатные бонусы в офисе",
                        "Увеличение числа совещаний",
                    ),
                    "answer": "Гибкое время начала работы",
                    "explanation": "«Flexible start times improve retention more than free office perks».",
                },
                {
                    "id": "en-b2-2",
                    "prompt": "Какое решение приняло большинство компаний в исследовании?",
                    "options": (
                        "Общее окно совместной работы с 10:00 до 14:00",
                        "Полный отказ от удалённой работы",
                        "Свободный график без общих часов",
                    ),
                    "answer": "Общее окно совместной работы с 10:00 до 14:00",
                    "explanation": "Компании выбрали «a four-hour shared window between ten and two».",
                },
            ),
        },
    },
    "it-pilot": {
        "lang": "it",
        "speech_lang": "it-IT",
        "dialogue": {
            "level": "A1–A2",
            "title": "Al mercato di quartiere",
            "lines": (
                "Venditore: Buongiorno! Che cosa desidera oggi?",
                "Giulia: Vorrei mezzo chilo di pomodori maturi e quattro pesche, per favore.",
                "Venditore: Subito. Vuole anche del basilico fresco? È appena arrivato.",
                "Giulia: Sì, grazie, un mazzetto. Quant'è in totale?",
                "Venditore: Sono sei euro e cinquanta.",
            ),
            "questions": (
                {
                    "id": "it-d-1",
                    "prompt": "Что дополнительно предложил продавец?",
                    "options": ("Свежий базилик", "Оливковое масло", "Свежий хлеб"),
                    "answer": "Свежий базилик",
                    "explanation": "Продавец спросил: «Vuole anche del basilico fresco?».",
                },
                {
                    "id": "it-d-2",
                    "prompt": "Сколько составила итоговая сумма?",
                    "options": ("6,50 €", "5,50 €", "7,00 €"),
                    "answer": "6,50 €",
                    "explanation": "«Sono sei euro e cinquanta» — 6 евро 50 центов.",
                },
            ),
        },
        "b1": {
            "level": "B1",
            "title": "Avviso in stazione",
            "lines": (
                "Annuncio: Il treno regionale per Firenze delle dieci e venti partirà oggi dal binario sei invece che dal binario tre.",
                "Il cambio è dovuto a un controllo tecnico programmato sulla linea.",
                "La partenza resta confermata in orario e non sono previsti ritardi.",
                "Il personale di stazione è disponibile vicino al sottopassaggio per assistere i passeggeri.",
            ),
            "questions": (
                {
                    "id": "it-b1-1",
                    "prompt": "С какого пути отправится поезд во Флоренцию?",
                    "options": ("С 6-го пути", "С 3-го пути", "С 10-го пути"),
                    "answer": "С 6-го пути",
                    "explanation": "Поезд «partirà oggi dal binario sei invece che dal binario tre».",
                },
                {
                    "id": "it-b1-2",
                    "prompt": "Ожидается ли задержка отправления?",
                    "options": ("Нет, отправление по расписанию", "Да, на 20 минут", "Поезд отменён"),
                    "answer": "Нет, отправление по расписанию",
                    "explanation": "«La partenza resta confermata in orario e non sono previsti ritardi».",
                },
            ),
        },
        "b2": {
            "level": "B2",
            "title": "Intervista sulle piste ciclabili",
            "lines": (
                "Giornalista: Negli ultimi due anni il comune ha ampliato la rete di piste ciclabili di oltre trenta chilometri.",
                "Urbanista: L'aumento dei ciclisti quotidiani dimostra che molte persone scelgono la bicicletta quando percepiscono percorsi sicuri e continui.",
                "Resta però una criticità: mancano ancora parcheggi custoditi vicino alle stazioni ferroviarie.",
                "Nel prossimo bilancio l'amministrazione intende investire proprio nell'integrazione tra bici e treno.",
            ),
            "questions": (
                {
                    "id": "it-b2-1",
                    "prompt": "Какая проблема остаётся нерешённой по словам урбаниста?",
                    "options": (
                        "Не хватает охраняемых велопарковок у вокзалов",
                        "Слишком мало людей пользуется велосипедом",
                        "Велодорожки слишком узкие для автобусов",
                    ),
                    "answer": "Не хватает охраняемых велопарковок у вокзалов",
                    "explanation": "«Mancano ancora parcheggi custoditi vicino alle stazioni ferroviarie».",
                },
                {
                    "id": "it-b2-2",
                    "prompt": "Во что администрация планирует вложиться в следующем бюджете?",
                    "options": (
                        "В интеграцию велосипеда и поезда",
                        "В строительство новых автопарковок",
                        "В закрытие велодорожек зимой",
                    ),
                    "answer": "В интеграцию велосипеда и поезда",
                    "explanation": "«Intende investire proprio nell'integrazione tra bici e treno».",
                },
            ),
        },
    },
}
