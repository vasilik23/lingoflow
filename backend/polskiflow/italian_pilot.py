"""Opt-in web pilot, separate from the public and native course registry."""

from functools import lru_cache
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.utils.translation import get_language

from polskiflow.package_courses import load_package_course

ITALIAN_PILOT_ID = "it-pilot"
_PILOT_COOKIE = "web_italian_pilot"
_PILOT_COOKIE_AGE = 180 * 24 * 60 * 60
_PILOT_COOKIE_SALT = "lingoflow.web-italian-pilot"

_PACKAGE_PATH = Path(__file__).parent / "learning" / "course_packages" / "italian-pilot-a1.json"
_COPY = {
    "ru": {
        "title": "Итальянский", "badge": "Курс",
        "start": "Начать курс", "resume": "Продолжить", "tasks": "Задания", "progress": "Готово",
        "note": "Прогресс по итальянскому сохраняется отдельно. Твой основной курс не переключается.",
        "home": "К заданиям курса", "progress_empty": "Здесь появятся пройденные задания.",
    },
    "pl": {
        "title": "Włoski", "badge": "Kurs",
        "start": "Zacznij kurs", "resume": "Kontynuuj", "tasks": "Zadania", "progress": "Ukończono",
        "note": "Postęp z włoskiego zapisuje się osobno. Twój główny kurs się nie zmienia.",
        "home": "Do zadań kursu", "progress_empty": "Tutaj pojawią się ukończone zadania.",
    },
    "en": {
        "title": "Italian", "badge": "Course",
        "start": "Start course", "resume": "Continue", "tasks": "Activities", "progress": "Completed",
        "note": "Italian progress is saved separately. Your main course stays the same.",
        "home": "Back to course activities", "progress_empty": "Finished activities will appear here.",
    },
}


_OPEN_LABELS = {
    "ru": ("Курс A1–B2", "Курс итальянского языка: уроки, чтение, слова и практика A1–B2."),
    "pl": ("Kurs A1–B2", "Kurs języka włoskiego: lekcje, czytanie, słowa i praktyka A1–B2."),
    "en": ("Course A1–B2", "Italian course: lessons, reading, words, and practice for A1–B2."),
}


# Web-only wording for the actual situations covered by the pilot catalogue.
_TOPIC_GOALS = {
    "cafe": (
        "Заказать напиток в кафе и попросить его с собой.",
        "Zamów napój w kawiarni i poproś o niego na wynos.",
        "Order a drink in a café and ask for it to go.",
    ),
    "station": (
        "Попросить билет на поезд и уточнить, в одну сторону он или туда-обратно.",
        "Poproś o bilet na pociąg i określ, czy ma być w jedną, czy w obie strony.",
        "Ask for a train ticket and say whether it is one-way or return.",
    ),
    "market": (
        "Узнать цену яблок, попросить нужное количество и спросить, можно ли оплатить картой.",
        "Zapytaj o cenę jabłek, poproś o odpowiednią ilość i zapytaj, czy można zapłacić kartą.",
        "Check the price of apples, ask for the amount you want and ask to pay by card.",
    ),
    "directions": (
        "Спросить, как пройти к музею, и понять простые указания.",
        "Zapytaj o drogę do muzeum i zrozum proste wskazówki.",
        "Ask how to get to the museum and understand simple directions.",
    ),
    "hotel": (
        "Сообщить о бронировании и спросить, во сколько завтрак.",
        "Poinformuj o rezerwacji i zapytaj, o której jest śniadanie.",
        "Tell reception you have a reservation and ask what time breakfast is.",
    ),
    "doctor": (
        "Сказать, что болит голова, и ответить на простой вопрос врача.",
        "Powiedz, że boli cię głowa, i odpowiedz na proste pytanie lekarza.",
        "Say that you have a headache and answer a simple question from the doctor.",
    ),
    "introductions": (
        "Назвать своё имя и спросить имя собеседника.",
        "Przedstaw się i zapytaj rozmówcę o imię.",
        "Say your name and ask the other person for theirs.",
    ),
    "daily-routine": (
        "Рассказать, во сколько встаёшь, и спросить собеседника о его распорядке.",
        "Powiedz, o której wstajesz, i zapytaj rozmówcę o jego plan dnia.",
        "Say when you get up and ask about someone else's daily routine.",
    ),
    "pharmacy": (
        "Попросить пластырь или термометр и узнать цену.",
        "Poproś o plastry lub termometr i zapytaj o cenę.",
        "Ask for plasters or a thermometer and check the price.",
    ),
    "post-office": (
        "Попросить отправить посылку и узнать, есть ли номер отслеживания.",
        "Poproś o nadanie paczki i zapytaj o numer śledzenia.",
        "Ask to send a parcel and check whether it has a tracking number.",
    ),
    "museum": (
        "Купить билет и спросить, до скольких открыт музей.",
        "Kup bilet i zapytaj, do której muzeum jest otwarte.",
        "Buy a ticket and ask what time the museum closes.",
    ),
    "home-repair": (
        "Сообщить о поломке и договориться, когда тебе помогут.",
        "Zgłoś usterkę i ustal termin wizyty fachowca.",
        "Report a problem and agree on a time for someone to help.",
    ),
    "city-bus": (
        "Узнать, идёт ли автобус в центр, и понять, где выйти.",
        "Zapytaj, czy autobus jedzie do centrum i gdzie wysiąść.",
        "Ask if the bus goes to the centre and find out where to get off.",
    ),
    "work-message": (
        "Попросить прислать файл и уточнить срок.",
        "Poproś o plik i ustal termin.",
        "Ask for a file and clarify when it’s needed.",
    ),
    "supermarket": (
        "Найти нужный продукт и попросить пакет на кассе.",
        "Znajdź potrzebny produkt i poproś o torbę przy kasie.",
        "Find a product and ask for a bag at the checkout.",
    ),
    "weekend-weather": (
        "Понять прогноз и перенести прогулку на солнечный день.",
        "Zrozum prognozę i przełóż spacer na słoneczny dzień.",
        "Understand a forecast and move a walk to a sunny day.",
    ),
    "airport": (
        "Найти новый выход на посадку и сказать, какой у тебя багаж.",
        "Znajdź nową bramkę i powiedz, jaki masz bagaż.",
        "Find the new gate and say what luggage you have.",
    ),
    "italian-class": (
        "Попросить повторить фразу и узнать, как пишется слово.",
        "Poproś o powtórzenie zdania i zapytaj o pisownię słowa.",
        "Ask someone to repeat a sentence and check how to spell a word.",
    ),
    "laundromat": (
        "Найти свободную стиральную машину и узнать, сколько длится программа.",
        "Znajdź wolną pralkę i zapytaj, ile trwa program.",
        "Find a free washer and ask how long the programme takes.",
    ),
    "family": (
        "Спросить о братьях и сёстрах и назвать возраст.",
        "Zapytaj o rodzeństwo i podaj wiek.",
        "Ask about siblings and say how old someone is.",
    ),
    "lost-found": (
        "Сообщить о пропаже сумки и спросить, где бюро находок.",
        "Zgłoś zagubienie torby i zapytaj o biuro rzeczy znalezionych.",
        "Report a missing bag and ask where lost and found is.",
    ),
    "wifi": (
        "Попросить пароль и объяснить, что Wi-Fi не работает.",
        "Poproś o hasło i powiedz, że Wi-Fi nie działa.",
        "Ask for the password and explain that the Wi-Fi is not working.",
    ),
    "bank-card": (
        "Спросить об оплате картой и сообщить, что карта не работает.",
        "Zapytaj o płatność kartą i powiedz, że karta nie działa.",
        "Ask to pay by card and explain that your card isn’t working.",
    ),
    "bike-rental": (
        "Взять велосипед напрокат и узнать цену за час.",
        "Wypożyczyć rower i zapytać o cenę za godzinę.",
        "Rent a bike and ask the price per hour.",
    ),
    "hobbies-music": (
        "Рассказать о своём хобби и спросить о любимой музыке.",
        "Opowiedzieć o swoim hobby i zapytać o ulubioną muzykę.",
        "Talk about your hobby and ask about favourite music.",
    ),
    "a2-past-weekend": (
        "Рассказать, что делал(а) на выходных, используя прошедшее время.",
        "Opowiedzieć, co robiłeś(-aś) w weekend w czasie przeszłym.",
        "Describe what you did at the weekend using the past tense.",
    ),
    "a2-restaurant-booking": (
        "Забронировать столик на вечер и предупредить об аллергии.",
        "Zarezerwować stolik na wieczór i zgłosić alergię.",
        "Book a table for the evening and mention a food allergy.",
    ),
    "a2-doctor-follow-up": (
        "Уточнить дозировку лекарства и спросить о повторном визите.",
        "Dopytać o dawkowanie leku i termin wizyty kontrolnej.",
        "Check medicine dosage and ask about a follow-up visit.",
    ),
    "a2-work-schedule": (
        "Попросить перенести встречу и согласовать новое время.",
        "Poprosić o przełożenie spotkania i ustalić nowy termin.",
        "Ask to reschedule a meeting and agree on a new time.",
    ),
    "a2-apartment-hunting": (
        "Уточнить аренду квартиры и какие коммунальные услуги включены.",
        "Dopytać o wynajem mieszkania i wliczone opłaty.",
        "Ask about an apartment rental and which utilities are included.",
    ),
    "a2-train-delay": (
        "Узнать о задержке поезда и успеть на пересадку.",
        "Dowiedzieć się o opóźnieniu pociągu i zdążyć na przesiadkę.",
        "Check a train delay and ask about making a connection.",
    ),
    "a2-shopping-return": (
        "Обменять размер или вернуть покупку по чеку.",
        "Wymienić rozmiar lub zwrócić zakup na podstawie paragonu.",
        "Exchange a size or return an item with a receipt.",
    ),
    "a2-city-directions": (
        "Понять подробный маршрут с перекрёстками и транспортом.",
        "Zrozumieć dokładną trasę z ulicami i transportem.",
        "Follow detailed city directions with turns and transit.",
    ),
    "a2-tech-support": (
        "Сообщить о сбое интернета и уточнить счёт.",
        "Zgłosić awarię internetu i wyjaśnić fakturę.",
        "Report an internet issue and clarify a monthly bill.",
    ),
    "a2-weekend-trip": (
        "Спланировать поездку на выходные и выбрать билеты.",
        "Zaplanować wyjazd weekendowy i wybrać bilety.",
        "Plan a weekend trip and choose train or bus tickets.",
    ),
    "b1-job-interview": (
        "Рассказать о прошлом опыте и условиях работы на собеседовании.",
        "Opowiedzieć o doświadczeniu i warunkach pracy na rozmowie.",
        "Describe past experience and job terms in an interview.",
    ),
    "b1-rental-contract": (
        "Обсудить договор аренды, залог и срок уведомления.",
        "Omówić umowę najmu, kaucję i okres wypowiedzenia.",
        "Discuss a rental contract, deposit, and notice period.",
    ),
    "b1-travel-claim": (
        "Оформить заявление при утере багажа и запросить компенсацию.",
        "Zgłosić zagubienie bagażu i złożyć wniosek o odszkodowanie.",
        "File a lost luggage report and request compensation.",
    ),
    "b1-remote-work": (
        "Высказать мнение о гибридном графике и аргументировать позицию.",
        "Wyrazić opinię o pracy hybrydowej i uzasadnić stanowisko.",
        "Express and justify an opinion on hybrid remote work.",
    ),
    "b2-budget-tradeoff": (
        "Обсудить перераспределение бюджета и упущенную возможность в прошлом.",
        "Omówić przesunięcie budżetu i warunek przeszły III stopnia.",
        "Negotiate budget trade-offs using past unreal conditionals.",
    ),
    "b2-data-ethics": (
        "Аргументировать необходимость аудита данных через benché + congiuntivo.",
        "Uzasadnić potrzebę audytu danych używając benché + congiuntivo.",
        "Argue for data auditing using benché + subjunctive.",
    ),
    "b2-urban-policy": (
        "Поставить условие городской реформы через a condizione che + congiuntivo.",
        "Postawić warunek zmian w mieście przez a condizione che + congiuntivo.",
        "Set conditions for urban policy using a condizione che + subjunctive.",
    ),
    "b2-consumer-rights": (
        "Отстоять право на возврат средств через per quanto + congiuntivo.",
        "Obronić prawo do pełnego zwrotu przez per quanto + congiuntivo.",
        "Assert consumer refund rights using per quanto + subjunctive.",
    ),
    "b1-project-deadline": (
        "Согласовать перенос сроков проекта и пообещать обновлённый план.",
        "Uzgodnić przesunięcie terminu projektu i obiecać zaktualizowany plan.",
        "Negotiate a project deadline extension and promise an updated plan.",
    ),
    "b1-medical-visit": (
        "Описать длительность симптомов и уточнить побочные эффекты.",
        "Opisać czas trwania objawów i zapytać o skutki uboczne.",
        "Describe symptom duration and ask about side effects.",
    ),
    "b1-service-ticket": (
        "Сообщить в поддержку о сбое после обновления и приложить скриншот.",
        "Zgłosić wsparciu błąd po aktualizacji i dołączyć zrzut ekranu.",
        "Report a post-update error to support and attach a screenshot.",
    ),
    "b1-course-feedback": (
        "Дать конструктивный отзыв о темпе обучения и предложить улучшения.",
        "Przekazać konstruktywną opinię o tempie nauki i zaproponować ulepszenia.",
        "Give constructive feedback on course pacing and suggest improvements.",
    ),
    "b2-contract-terms": (
        "Предложить поэтапную оплату и условный компромисс в переговорах.",
        "Zaproponować płatność etapową i kompromis warunkowy w negocjacjach.",
        "Propose milestone payments and a conditional compromise in negotiations.",
    ),
    "b2-media-sources": (
        "Проверить первоисточник, методологию и различить корреляцию и причину.",
        "Zweryfikować źródło pierwotne, metodologię oraz rozróżnić korelację i przyczynowość.",
        "Verify primary sources, methodology, and distinguish correlation from causation.",
    ),
    "b2-async-work": (
        "Аргументировать письменные обновления и правила для редких созвонов.",
        "Uzasadnić pisemne aktualizacje i zasady zwoływania spotkań na żywo.",
        "Advocate for written updates and clear rules for live calls.",
    ),
    "b2-sustainability": (
        "Сформулировать измеримые цели по выбросам и шаги в логистике.",
        "Sformułować mierzalne cele redukcji emisji i kroki w logistyce.",
        "Formulate verifiable emissions targets and practical logistics steps.",
    ),
    "library": (
        "Взять книгу в библиотеке и узнать срок возврата.",
        "Wypożycz książkę i zapytaj o termin zwrotu.",
        "Borrow a book and check the due date.",
    ),
    "meeting-friends": (
        "Пригласить друга и договориться, где встретиться.",
        "Zaproś znajomego i ustal miejsce spotkania.",
        "Invite a friend and agree on where to meet.",
    ),
    "appointment": (
        "Записаться на стрижку и согласовать день и время.",
        "Umów się na strzyżenie i ustal dzień oraz godzinę.",
        "Book a haircut and agree on a day and time.",
    ),
    "restaurant": (
        "Попросить столик на двоих, заказать блюдо и попросить счёт.",
        "Poproś o stolik dla dwóch osób, zamów danie i poproś o rachunek.",
        "Ask for a table for two, order a dish and ask for the bill.",
    ),
    "clothes-shop": (
        "Попросить нужный размер и узнать, где примерочная.",
        "Poproś o potrzebny rozmiar i zapytaj, gdzie jest przymierzalnia.",
        "Ask for your size and find the fitting room.",
    ),
    "b1-banking-dispute": (
        "Вежливо уточнить списание и оспорить незнакомый платёж.",
        "Uprzejmie wyjaśnić obciążenie i zakwestionować nieznaną płatność.",
        "Politely clarify a bank charge and dispute an unrecognised payment.",
    ),
    "b1-team-onboarding": (
        "Спросить о рабочих инструментах и поблагодарить коллег за помощь.",
        "Zapytać o narzędzia pracy i podziękować zespołowi za wsparcie.",
        "Ask about team tools and thank colleagues for onboarding help.",
    ),
    "b2-energy-transition": (
        "Аргументировать выгоду энергоперехода и снижение выбросов.",
        "Uargumentować korzyści transformacji energetycznej i redukcji emisji.",
        "Argue for urban energy transition and emissions reduction.",
    ),
    "b2-public-debate": (
        "Корректно возразить в дискуссии и опереться на факты.",
        "Kulturalnie polemizować w dyskusji i oprzeć się na faktach.",
        "Disagree politely in a debate and anchor arguments in facts.",
    ),
    "b1-public-services": (
        "Уточнить документы для справки и заполнить форму в учреждении.",
        "Dopytać o dokumenty do zaświadczenia i wypełnić wniosek.",
        "Check required documents for a certificate and fill out a form.",
    ),
    "b1-health-habits": (
        "Рассказать о полезных привычках, сне и ежедневном режиме.",
        "Opowiedzieć o zdrowych nawykach, śnie i codziennej rutynie.",
        "Talk about healthy habits, sleep, and daily routines.",
    ),
    "b2-supply-chain": (
        "Описать задержки поставок и оценить альтернативных поставщиков.",
        "Opisać opóźnienia dostaw i ocenić alternatywnych dostawców.",
        "Describe supply delays and evaluate alternative suppliers.",
    ),
    "b2-digital-privacy": (
        "Обсудить явное согласие пользователя и защиту личных данных.",
        "Omówić wyraźną zgodę użytkownika i ochronę danych osobowych.",
        "Discuss explicit user consent and personal data protection.",
    ),
    "a2-museum-visit": (
        "Купить билет на выставку и уточнить правила посещения музея.",
        "Kupić bilet na wystawę i zapytać o zasady zwiedzania muzeum.",
        "Buy an exhibition ticket and check museum visiting rules.",
    ),
    "a2-family-dinner": (
        "Поблагодарить за угощение и поддержать беседу за семейным ужином.",
        "Podziękować za kolację i podtrzymać rozmowę przy stole.",
        "Compliment the meal and keep conversation going at a family dinner.",
    ),
    "b1-project-review": (
        "Подвести итоги спринта и согласовать приоритеты следующей фазы.",
        "Podsumować sprint i ustalić priorytety kolejnego etapu.",
        "Summarise sprint results and align next-phase priorities.",
    ),
    "b2-climate-policy": (
        "Аргументировать модернизацию транспорта и зелёные инвестиции в городе.",
        "Uargumentować modernizację transportu i zielone inwestycje w mieście.",
        "Argue for upgrading city transit and long-term green investment.",
    ),
    "a2-hobbies-weekends": (
        "Рассказать о выходных, велосипеде, фотографии и прогулках.",
        "Opowiedzieć o weekendzie, rowerze, fotografii i spacerach.",
        "Talk about weekends, cycling, photography, and park walks.",
    ),
    "a2-bank-transfer": (
        "Оформить банковский перевод и уточнить комиссию и квитанцию.",
        "Zlecić przelew bankowy i zapytać o prowizję oraz potwierdzenie.",
        "Make a bank transfer and check fees and receipts.",
    ),
    "b1-software-update": (
        "Сообщить о плановом обновлении сервиса и улучшении стабильности.",
        "Poinformować o aktualizacji usługi i poprawie stabilności.",
        "Communicate scheduled maintenance and stability improvements.",
    ),
    "b2-media-literacy": (
        "Проверить первоисточник новости и критически оценить заголовок.",
        "Zweryfikować źródło wiadomości i krytycznie ocenić nagłówek.",
        "Verify primary news sources and assess headlines critically.",
    ),
    "a2-grocery-market": (
        "Выбрать свежие продукты и попросить нарезать сыр.",
        "Wybrać świeże produkty i poprosić o pokrojenie sera.",
        "Pick fresh produce and ask for sliced cheese.",
    ),
    "a2-post-package": (
        "Отправить посылку и уточнить номер отслеживания.",
        "Nadać paczkę i zapytać o numer śledzenia.",
        "Send a parcel and ask for a tracking number.",
    ),
    "b1-client-meeting": (
        "Согласовать ожидания клиента и следующие шаги.",
        "Ustalić oczekiwania klienta i kolejne kroki.",
        "Align on client expectations and next steps.",
    ),
    "b2-sustainable-cities": (
        "Обсудить зелёные зоны и сокращение трафика в мегаполисе.",
        "Omówić tereny zielone i ograniczanie ruchu w mieście.",
        "Discuss green spaces and urban traffic reduction.",
    ),
    "a2-clothes-sizes": (
        "Попросить другой размер и узнать о возврате.",
        "Poprosić o inny rozmiar i zapytać o zwrot.",
        "Ask for another size and check return terms.",
    ),
    "a2-car-rental": (
        "Проверить страховку, топливо и время возврата авто.",
        "Sprawdzić ubezpieczenie, paliwo i godzinę zwrotu auta.",
        "Check insurance, fuel policy, and return time.",
    ),
    "b1-quarterly-review": (
        "Подвести итоги квартала и наметить цели на следующий.",
        "Podsumować kwartał i ustalić cele na kolejny.",
        "Summarise quarterly results and set next goals.",
    ),
    "b2-energy-efficiency": (
        "Оценить модернизацию зданий и снижение расхода энергии.",
        "Ocenić modernizację budynków i redukcję zużycia energii.",
        "Assess building upgrades and energy savings.",
    ),
    "a2-pet-care": (
        "Записать питомца на осмотр и уточнить кормление.",
        "Umówić pupila na wizytę i zapytać o karmienie.",
        "Book a vet check-up and ask about feeding.",
    ),
    "a2-local-events": (
        "Купить билеты на мероприятие и уточнить вход.",
        "Kupić bilety na wydarzenie i zapytać o wejście.",
        "Buy event tickets and check entrance details.",
    ),
    "b1-vendor-negotiation": (
        "Согласовать сроки поставки и условия гарантии.",
        "Ustalić terminy dostawy i warunki gwarancji.",
        "Align on delivery timelines and warranty terms.",
    ),
    "b2-cloud-migration": (
        "Спланировать поэтапный перенос сервисов без простоя.",
        "Zaplanować etapowe przeniesienie usług bez przestojów.",
        "Plan phased service migration with zero downtime.",
    ),
}


def italian_topic_goal(topic_id, locale):
    return _TOPIC_GOALS.get(topic_id, ("", "", ""))[{"pl": 1, "en": 2}.get(locale, 0)]


_TOPIC_COPY = {
    "ru": ("Практика по теме", "К теме", "Здесь число выполненных заданий, а не оценка уровня языка."),
    "pl": ("Ćwiczenia z tego tematu", "Wróć do tematu", "To liczba ukończonych zadań, a nie ocena poziomu języka."),
    "en": ("Practise this topic", "Back to topic", "This counts completed activities. It does not assess your language level."),
}


def italian_topic_copy(locale):
    practice, back, progress = _TOPIC_COPY.get(locale, _TOPIC_COPY["ru"])
    return {"practice": practice, "back": back, "progress": progress}


def italian_public_entry_enabled() -> bool:
    return bool(settings.ITALIAN_PILOT_OPEN_TO_LEARNERS
                and settings.STUDY_ACCOUNT_SYNC_ENABLED and settings.STUDY_LANGUAGE_SWITCH_ENABLED)


def italian_pilot_allowed(user) -> bool:
    if user is None or not (settings.STUDY_ACCOUNT_SYNC_ENABLED and settings.STUDY_LANGUAGE_SWITCH_ENABLED):
        return False
    try:
        account = UUID(user.id)
        if settings.ITALIAN_PILOT_OPEN_TO_LEARNERS:
            return True
        return account == UUID(settings.ITALIAN_PILOT_OWNER_ID.strip())
    except (AttributeError, TypeError, ValueError):
        return False


def italian_pilot_copy(*, selected=False):
    locale = (get_language() or "ru").split("-", 1)[0].lower()
    copy = _COPY.get(locale, _COPY["ru"])

    badge, scope = _OPEN_LABELS.get(locale, _OPEN_LABELS["ru"])
    opened = settings.ITALIAN_PILOT_OPEN_TO_LEARNERS
    if not selected and not opened:
        return copy
    note = scope if selected else f"{scope} {copy['note']}"
    return {**copy, "badge": badge if opened else copy["badge"], "note": note}


def italian_web_selected(request):
    user = getattr(request, "supabase_user", None)
    if not italian_pilot_allowed(user):
        return False
    if getattr(user, "study_language", "") == ITALIAN_PILOT_ID:
        return True
    return request.get_signed_cookie(
        _PILOT_COOKIE, default="", salt=_PILOT_COOKIE_SALT, max_age=_PILOT_COOKIE_AGE,
    ) == user.id


def select_italian_web(response, user):
    # The browser preference must never overwrite the native PL/ES account preference.
    response.set_signed_cookie(
        _PILOT_COOKIE, user.id, salt=_PILOT_COOKIE_SALT, max_age=_PILOT_COOKIE_AGE,
        secure=settings.AUTH_COOKIE_SECURE, httponly=True, samesite="Lax", path="/",
    )


def clear_italian_web(response, request):
    if _PILOT_COOKIE in request.COOKIES:
        response.delete_cookie(_PILOT_COOKIE, path="/", samesite="Lax")


@lru_cache(maxsize=1)
def italian_pilot_course():
    return load_package_course(_PACKAGE_PATH)
