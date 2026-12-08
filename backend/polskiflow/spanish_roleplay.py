"""Small, optional text roleplays for selected Spanish missions."""

from django.urls import reverse

from polskiflow.spanish_lessons import interface_language


def turn(line, *choices):
    return {"line": line, "choices": [{"label": label, "target": target} for label, target in choices]}


def ending(line, reached):
    return {"line": line, "choices": [], "result": "success" if reached else "miss"}


SCENARIOS = {
    "shopping": {
        "nodes": {
            "start": turn("Buenos días. ¿Qué desea?",
                          ("Quisiera una barra de pan, por favor.", "bread"),
                          ("Quisiera un kilo de manzanas, por favor.", "apples")),
            "bread": turn("Aquí tiene su barra de pan. ¿Algo más?",
                          ("No, gracias. ¿Cuánto cuesta?", "price"),
                          ("No, gracias. Hasta luego.", "leave")),
            "apples": turn("Aquí tiene las manzanas. ¿Algo más?",
                           ("Perdone, quería pan. ¿Cuánto cuesta una barra?", "price"),
                           ("No, solo las manzanas, gracias.", "fruit")),
            "price": ending("La barra de pan cuesta un euro con veinte.", True),
            "leave": ending("Hasta luego. Que tenga un buen día.", False),
            "fruit": ending("Muy bien. Aquí tiene las manzanas.", False),
        },
        "copy": {
            "ru": ("Попроси батон хлеба и узнай его цену.", "Теперь ты знаешь, сколько стоит хлеб.",
                   "Цену хлеба пока не назвали. В конце спроси: ¿Cuánto cuesta?"),
            "pl": ("Poproś o bagietkę i dowiedz się, ile kosztuje.", "Wiesz już, ile kosztuje bagietka.",
                   "Nie znasz jeszcze ceny bagietki. Na koniec zapytaj: ¿Cuánto cuesta?"),
            "en": ("Ask for a loaf of bread and find out the price.", "You found out how much the bread costs.",
                   "You didn't get the price of the bread. Try asking ¿Cuánto cuesta? before leaving."),
        },
    },
    "a2-reschedule": {
        "nodes": {
            "start": turn("¿Seguimos con la reunión del martes?",
                          ("El martes no puedo. ¿Podemos cambiar la reunión?", "options"),
                          ("Sí, el martes me viene bien.", "confirm")),
            "options": turn("Claro. ¿Qué día te viene bien?",
                            ("¿Te viene bien el miércoles a las cuatro?", "wednesday"),
                            ("¿Te viene bien el jueves a las cinco?", "thursday")),
            "confirm": turn("Perfecto, entonces nos vemos el martes.",
                            ("Perdona, el martes no puedo. ¿Quedamos el jueves a las cinco?", "thursday"),
                            ("De acuerdo, hasta el martes.", "tuesday")),
            "thursday": ending("Sí, el jueves a las cinco me viene bien. ¡Hasta entonces!", True),
            "wednesday": ending("El miércoles a esa hora no puedo. ¿Puedes otro día?", False),
            "tuesday": ending("Hasta el martes, entonces.", False),
        },
        "copy": {
            "ru": ("Во вторник ты не можешь. Перенеси встречу на четверг, на пять вечера.",
                   "Договорились: встреча в четверг в пять.",
                   "Время пока не согласовано. Предложи нужный день и час: el jueves a las cinco."),
            "pl": ("Nie możesz we wtorek. Przełóż spotkanie na czwartek na piątą po południu.",
                   "Spotkanie zostało przełożone na czwartek na piątą.",
                   "Nie udało się ustalić terminu. Zaproponuj właściwy dzień i godzinę: el jueves a las cinco."),
            "en": ("You can't meet on Tuesday. Move the meeting to Thursday at 5 p.m.",
                   "You agreed to meet on Thursday at five.",
                   "The new time isn't agreed yet. Try specifying el jueves a las cinco."),
        },
    },
    "a2-pharmacy": {
        "nodes": {
            "start": turn("Buenos días. ¿En qué puedo ayudarle?",
                          ("Desde ayer me duele la garganta. ¿Puedo ver el prospecto?", "leaflet"),
                          ("Buenos días. Estoy mirando, gracias.", "questions")),
            "leaflet": turn("Sí, claro. ¿Quiere que se lo enseñe antes de comprar?",
                            ("Sí, por favor. Quiero leerlo con calma.", "read"),
                            ("No, gracias. Solo estaba preguntando.", "leave")),
            "questions": turn("De acuerdo. ¿Tiene alguna pregunta?",
                              ("No, muchas gracias.", "goodbye"),
                              ("Sí. Me duele la garganta. ¿Dónde puedo leer el prospecto?", "read")),
            "read": ending("Aquí tiene el prospecto. Puede leerlo antes de decidir.", True),
            "leave": ending("No hay problema. Si tiene preguntas, estoy aquí.", False),
            "goodbye": ending("De nada. Que tenga un buen día.", False),
        },
        "copy": {
            "ru": ("Скажи, что у тебя болит горло, и попроси показать инструкцию к лекарству.",
                   "Тебе показали инструкцию к лекарству.",
                   "Инструкцию пока не показали. Спроси: ¿Puedo ver el prospecto?"),
            "pl": ("Powiedz, że boli cię gardło, i poproś o ulotkę leku.",
                   "Udało ci się poprosić o ulotkę leku.",
                   "Jeszcze nie masz ulotki. Zapytaj: ¿Puedo ver el prospecto?"),
            "en": ("Say that you have a sore throat and ask to see the medicine leaflet.",
                   "You got to see the medicine leaflet.",
                   "You haven't seen the leaflet yet. Try asking ¿Puedo ver el prospecto?"),
        },
    },
    "directions": {
        "nodes": {
            "start": turn("Hola, ¿puedo ayudarte?",
                          ("Perdona, ¿dónde está la estación?", "station"),
                          ("Perdona, ¿está lejos?", "vague")),
            "station": turn("¿La estación de tren o la de autobuses?",
                            ("La de autobuses, por favor.", "bus"),
                            ("La de tren, por favor.", "train")),
            "vague": turn("¿Qué lugar buscas?",
                          ("Busco la estación de tren.", "train"),
                          ("Busco el museo.", "museum")),
            "train": ending("Sigue recto y gira a la derecha. La estación está junto al parque.", True),
            "bus": ending("La estación de autobuses está al final de esta calle, a la izquierda.", False),
            "museum": ending("El museo está en la plaza, frente al ayuntamiento.", False),
        },
        "copy": {
            "ru": ("Ты ищешь железнодорожный вокзал. Узнай, как до него дойти.",
                   "Ты получил маршрут до нужного вокзала.",
                   "Собеседник объяснил дорогу в другое место. Попробуй уточнить: la estación de tren."),
            "pl": ("Szukasz dworca kolejowego. Dowiedz się, jak tam dojść.",
                   "Wiesz już, jak dojść na właściwy dworzec.",
                   "Rozmówca podał drogę w inne miejsce. Spróbuj doprecyzować: la estación de tren."),
            "en": ("You're looking for the train station. Find out how to walk there.",
                   "You got directions to the station you wanted.",
                   "You got directions somewhere else. Try specifying la estación de tren."),
        },
    },
    "a2-order-mixup": {
        "nodes": {
            "start": turn("¿Está todo bien?",
                          ("Sí, gracias.", "bill"),
                          ("Perdone, pedí una sopa y me trajeron una ensalada.", "change")),
            "change": turn("Lo siento. ¿Quiere que se la cambie?",
                           ("Sí, por favor. Quería la sopa.", "soup"),
                           ("No, gracias. Me quedo con la ensalada.", "salad")),
            "bill": turn("Perfecto. ¿Le traigo la cuenta?",
                         ("Sí, la cuenta, por favor.", "pay"),
                         ("Un momento. Pedí una sopa, no una ensalada. ¿Puede cambiarla?", "soup")),
            "soup": ending("Claro. Ahora le traigo la sopa.", True),
            "salad": ending("De acuerdo. Le dejo la ensalada.", False),
            "pay": ending("Claro. Ahora le traigo la cuenta.", False),
        },
        "copy": {
            "ru": ("Ты заказал суп, но принесли салат. Попроси заменить блюдо.",
                   "Официант понял, что случилось, и принесёт суп.",
                   "Заказ остался прежним. Можно объяснить ошибку и попросить заменить блюдо."),
            "pl": ("Zamawiasz zupę, ale dostajesz sałatkę. Poproś o wymianę dania.",
                   "Kelner rozumie, co się stało, i przyniesie zupę.",
                   "Zamówienie się nie zmieniło. Możesz wyjaśnić pomyłkę i poprosić o wymianę."),
            "en": ("You ordered soup but got a salad. Ask the server to replace it.",
                   "The server understood what happened and will bring the soup.",
                   "The order hasn't changed. Try explaining the mix-up and asking for the soup."),
        },
    },
    "a2-doctor-appointment": {
        "nodes": {
            "start": turn("Centro de salud, buenos días. ¿En qué puedo ayudarle?",
                          ("Buenos días, quería pedir cita con el médico de cabecera.", "slot"),
                          ("Buenos días, ¿a qué hora cierran hoy?", "hours")),
            "slot": turn("Tenemos hueco mañana a las diez y media. ¿Le viene bien?",
                         ("Sí, perfecto. Me viene muy bien a las diez y media.", "booked"),
                         ("No puedo esa semana, ya llamaré otro día.", "cancelled")),
            "hours": turn("Cerramos a las ocho. ¿Necesita pedir cita con algún médico?",
                          ("Sí, por favor. Quería cita para mañana por la mañana.", "booked"),
                          ("No, solo preguntaba el horario. Gracias.", "leave")),
            "booked": ending("Estupendo, queda reservada su cita para mañana a las diez y media.", True),
            "cancelled": ending("De acuerdo. Llame cuando quiera para buscar otro hueco.", False),
            "leave": ending("De nada. Que tenga un buen día.", False),
        },
        "copy": {
            "ru": ("Позвони в поликлинику и запишись на приём к врачу на завтрашнее утро.",
                   "Запись подтверждена: завтра в 10:30.",
                   "Приём пока не назначен. Попроси записаться: quería pedir cita."),
            "pl": ("Zadzwoń do przychodni i umów wizytę u lekarza na jutro rano.",
                   "Wizyta została umówiona na jutro na 10:30.",
                   "Nie umówiłeś jeszcze wizyty. Poproś o termin: quería pedir cita."),
            "en": ("Call the clinic and book a doctor's appointment for tomorrow morning.",
                   "Your appointment is confirmed for tomorrow at 10:30.",
                   "No appointment was booked yet. Try asking: quería pedir cita."),
        },
    },
    "b1-job-interview": {
        "nodes": {
            "start": turn("Gracias por venir. ¿Qué experiencia traes para este puesto?",
                          ("He trabajado cuatro años en atención al cliente y busco un equipo donde pueda coordinar proyectos.", "fit"),
                          ("La verdad es que no he leído bien la oferta todavía.", "unprepared")),
            "fit": turn("Muy interesante. ¿Por qué te gustaría trabajar en nuestra empresa?",
                        ("Porque valoráis la formación continua y puedo aportar organización al equipo.", "hired"),
                        ("Solo porque está cerca de mi casa.", "weak")),
            "unprepared": turn("Entiendo. ¿Puedes contarme al menos en qué proyectos has trabajado antes?",
                               ("Sí, he coordinado proyectos de soporte durante cuatro años y me interesa crecer aquí.", "hired"),
                               ("Prefiero no hablar de trabajos anteriores.", "leave")),
            "hired": ending("Muchas gracias, tu perfil encaja muy bien. Te llamaremos esta semana para la segunda fase.", True),
            "weak": ending("Gracias por tu tiempo. Seguimos valorando otras candidaturas.", False),
            "leave": ending("De acuerdo, damos por terminada la entrevista. ¡Buen día!", False),
        },
        "copy": {
            "ru": ("Пройди мини-собеседование: расскажи о своём опыте и объясни, чем ты полезен команде.",
                   "Тебя пригласили на следующий этап собеседования!",
                   "Мотивация пока звучит неубедительно. Расскажи о своём опыте и пользе для команды."),
            "pl": ("Przejdź mini-rozmowę kwalifikacyjną: opowiedz o doświadczeniu i swojej motywacji.",
                   "Zaproszono cię do drugiego etapu rekrutacji!",
                   "Motywacja brzmi jeszcze słabo. Opowiedz o doświadczeniu i wartości dla zespołu."),
            "en": ("Complete a short job interview: present your experience and explain how you can help the team.",
                   "You made it to the second interview stage!",
                   "Your motivation sounded unclear. Highlight your experience and what you bring to the team."),
        },
    },
    "b1-rental-contract": {
        "nodes": {
            "start": turn("Aquí tiene el borrador del contrato de alquiler. ¿Tiene alguna duda antes de firmar?",
                          ("Sí, me gustaría aclarar si los gastos de comunidad están incluidos en el alquiler.", "fees"),
                          ("No, firmo ahora mismo sin leer nada.", "rushed")),
            "fees": turn("La comunidad está incluida, pero el agua y la luz se pagan aparte. ¿Quiere revisar también la cláusula de la fianza?",
                         ("Sí, por favor. ¿Cuándo se devuelve la fianza al terminar el contrato?", "agreed"),
                         ("Da igual, no me importa cuándo se devuelva.", "careless")),
            "rushed": turn("Le recomiendo revisar al menos los gastos mensuales y la fianza antes de firmar.",
                           ("Tiene razón. ¿Los gastos de comunidad están incluidos y el agua se paga aparte?", "agreed"),
                           ("Prefiero no perder tiempo con los detalles.", "careless")),
            "agreed": ending("Perfecto, todo queda reflejado por escrito y la fianza se devuelve en treinta días tras entregar las llaves.", True),
            "careless": ending("Sin aclarar los gastos ni la fianza puede haber malentendidos después. Conviene preguntarlo antes de firmar.", False),
        },
        "copy": {
            "ru": ("Обсуди договор аренды перед подписанием: уточни коммунальные расходы и условия возврата залога.",
                   "Условия согласованы и зафиксированы в договоре!",
                   "Важные пункты остались без ответа. Уточни коммунальные расходы (gastos) и залог (fianza)."),
            "pl": ("Omów umowę najmu przed podpisaniem: dopytaj o opłaty administracyjne i zwrot kaucji.",
                   "Warunki zostały wyjaśnione i zapisane w umowie!",
                   "Ważne punkty pozostały niejasne. Zapytaj o opłaty (gastos) i kaucję (fianza)."),
            "en": ("Review the rental contract before signing: clarify building fees and the deposit return terms.",
                   "All terms are clarified and recorded in the lease!",
                   "Key clauses remained unclear. Ask about monthly fees (gastos) and the deposit (fianza)."),
        },
    },
    "b2-budget-negotiation": {
        "nodes": {
            "start": turn("El proveedor ha subido los costes un veinte por ciento este trimestre. ¿Cómo propones cubrir la diferencia?",
                          ("Si hubiéramos cerrado el acuerdo en marzo, habríamos evitado la subida; aun así, propongo reasignar parte de las campañas secundarias.", "reallocate"),
                          ("No hay nada que hacer, deberíamos cancelar todo el proyecto hoy mismo.", "cancel")),
            "reallocate": turn("Es una salida razonable, pero ¿cómo garantizamos que no baje la calidad del lanzamiento?",
                               ("Podemos hacerlo siempre que mantengamos intacto el presupuesto de pruebas y soporte.", "approved"),
                               ("Recortaremos también todas las pruebas para ahorrar más.", "risky")),
            "cancel": turn("Cancelar supondría perder seis meses de trabajo. ¿No podrías plantear un ajuste parcial del presupuesto?",
                           ("Tienes razón: podemos reasignar recursos secundarios siempre que mantengamos la calidad del producto.", "approved"),
                           ("Prefiero no tocar ninguna partida y parar el lanzamiento.", "risky")),
            "approved": ending("De acuerdo, presento esta reasignación al comité hoy mismo. Muy buen planteamiento.", True),
            "risky": ending("Esa opción pone en riesgo el lanzamiento. Conviene defender la calidad y buscar una reasignación equilibrada.", False),
        },
        "copy": {
            "ru": ("Проведи переговоры о бюджете: предложи перераспределение ресурсов и защити качество запуска.",
                   "Комитет одобрит твой сбалансированный план перераспределения!",
                   "Решение выглядит рискованным. Предложи перераспределить ресурсы (reasignar recursos) при сохранении качества."),
            "pl": ("Przeprowadź negocjacje budżetowe: zaproponuj przesunięcie środków i obroń jakość wdrożenia.",
                   "Zarząd zaakceptuje twój wyważony plan przesunięcia budżetu!",
                   "Ta opcja jest zbyt ryzykowna. Zaproponuj reasignar recursos przy utrzymaniu jakości."),
            "en": ("Negotiate the quarterly budget: propose reallocating resources while protecting launch quality.",
                   "Your balanced reallocation proposal is ready for committee approval!",
                   "That option risks the launch. Propose reallocating secondary funds while maintaining quality."),
        },
    },
}
UI = {
    "ru": {"title": "Разыграй диалог", "reply": "Что ответишь?", "you": "Ты", "partner": "Собеседник",
           "restart": "Попробовать иначе", "skip": "Перейти к письму"},
    "pl": {"title": "Odegraj dialog", "reply": "Co odpowiesz?", "you": "Ty", "partner": "Rozmówca",
           "restart": "Spróbuj inaczej", "skip": "Przejdź do pisania"},
    "en": {"title": "Role-play the dialogue", "reply": "What will you say?", "you": "You", "partner": "Partner",
           "restart": "Try a different reply", "skip": "Go to writing"},
}


def roleplay_context(lesson_id):
    scenario = SCENARIOS.get(lesson_id)
    if not scenario:
        return None
    language = interface_language()
    goal, success, miss = scenario["copy"].get(language, scenario["copy"]["ru"])
    return {
        **UI.get(language, UI["ru"]),
        "goal": goal,
        "flow": {"nodes": scenario["nodes"], "results": {"success": success, "miss": miss}},
        "complete_url": reverse("spanish-interactive-complete", kwargs={"lesson_id": lesson_id, "kind": "roleplay"}),
    }
