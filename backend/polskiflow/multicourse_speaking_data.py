"""Curated A1-B2 speaking, interaction, sequence, and free-production scenarios for ES, EN, IT."""

from __future__ import annotations

from polskiflow.domain.interaction_scenarios import (
    FreeProductionScenario,
    InteractionScenario,
    ScenarioOption,
    SequenceBlock,
    SequenceScenario,
    SpeakingScenario,
)

COURSE_SPEAKING_LANG = {
    "es": "es",
    "en": "en",
    "it-pilot": "it",
}

_ES_SPEAKING = (
    SpeakingScenario(
        id="es-spk-a1-cafe",
        level="A1",
        title="Заказ в кафе и короткое знакомство",
        situation="Estás en una cafetería en Madrid y hablas con un compañero nuevo del curso.",
        task="Представься, закажи напиток и спроси собеседника, откуда он и чем занимается.",
        preparation_seconds=45,
        response_seconds=90,
        outline=(
            "Поздоровайся и назови своё имя и город.",
            "Вежливо закажи кофе или чай («Quisiera…» / «Para mí…»).",
            "Задай 1–2 простых вопроса собеседнику.",
        ),
        checklist=(
            "Я поздоровался и назвал имя.",
            "Я использовал вежливую формулу заказа.",
            "Я задал вопрос собеседнику.",
        ),
        sample_answer="¡Hola! Me llamo Ana y soy de Varsovia. Para mí un café con leche, por favor. ¿Y tú, de dónde eres?",
    ),
    SpeakingScenario(
        id="es-spk-a2-weekend",
        level="A2",
        title="Рассказ о выходных и планах",
        situation="Tu amigo te pregunta qué hiciste el fin de semana pasado y qué planes tienes para el próximo.",
        task="Расскажи, как прошли прошлые выходные, и предложи совместный план на следующие.",
        preparation_seconds=45,
        response_seconds=120,
        outline=(
            "Назови 2 события прошлых выходных в прошедшем времени.",
            "Опиши, что тебе понравилось больше всего.",
            "Предложи встретиться в субботу и уточни время.",
        ),
        checklist=(
            "Я использовал прошедшее время для прошлых выходных.",
            "Я выразил своё впечатление.",
            "Я сделал конкретное предложение на следующие выходные.",
        ),
        sample_answer="El fin de semana pasado fui al parque con unos amigos y cocinamos juntos. Me gustó mucho descansar al aire libre. ¿Quedamos este sábado por la tarde para tomar algo?",
    ),
    SpeakingScenario(
        id="es-spk-b1-remote",
        level="B1",
        title="Мнение об удалённой работе",
        situation="En una charla del equipo debatís si es mejor trabajar desde casa o en la oficina.",
        task="Выскажи своё мнение: назови один плюс, один минус удалённой работы и предложи компромисс.",
        preparation_seconds=45,
        response_seconds=150,
        outline=(
            "Сформулируй свою позицию с помощью «En mi opinión…».",
            "Приведи один аргумент за и один против.",
            "Предложи гибридный формат как решение.",
        ),
        checklist=(
            "Я чётко обозначил свою позицию.",
            "Я привёл аргумент за и аргумент против.",
            "Я предложил практичный компромисс.",
        ),
        sample_answer="En mi opinión, trabajar desde casa ahorra mucho tiempo de transporte y ayuda a concentrarse. Sin embargo, a veces cuesta desconectar y se pierde el contacto diario con el equipo. Por eso creo que un modelo híbrido de dos días en la oficina funciona mejor.",
    ),
    SpeakingScenario(
        id="es-spk-b2-city",
        level="B2",
        title="Аргументация: транспорт в центре города",
        situation="El ayuntamiento propone limitar el tráfico privado en el centro histórico.",
        task="Оцени инициативу с двух сторон (жители и бизнес) и сделай взвешенный вывод.",
        preparation_seconds=45,
        response_seconds=180,
        outline=(
            "Кратко обозначь суть предложения и его цель.",
            "Сравни интересы жителей и владельцев магазинов.",
            "Сформулируй условие, при котором мера будет успешной.",
        ),
        checklist=(
            "Я сопоставил две разные точки зрения.",
            "Я использовал связки контраста и вывода («sin embargo», «por lo tanto»).",
            "Я сформулировал взвешенный вывод с условием.",
        ),
        sample_answer="Limitar el tráfico en el centro reduce el ruido y mejora la calidad del aire para los vecinos. No obstante, los comercios pequeños temen perder clientes si no hay alternativas cómodas. Por lo tanto, la medida solo tendrá éxito si se refuerza antes el transporte público.",
    ),
)

_ES_CHOICE = (
    InteractionScenario(
        id="es-int-a1-shop",
        level="A1",
        mode="Взаимодействие",
        title="Уточнить цену в магазине",
        situation="В магазине ты хочешь узнать цену куртки и вежливо обратиться к продавцу.",
        prompt="Какая реплика звучит естественно?",
        options=(
            ScenarioOption("a", "Perdone, ¿cuánto cuesta esta chaqueta?"),
            ScenarioOption("b", "Hola, quiero saber dinero chaqueta."),
            ScenarioOption("c", "Gracias, hasta mañana."),
        ),
        correct_option_id="a",
        explanation="«Perdone, ¿cuánto cuesta…?» — вежливый и точный вопрос о цене.",
    ),
    InteractionScenario(
        id="es-int-a2-reschedule",
        level="A2",
        mode="Взаимодействие",
        title="Перенести встречу",
        situation="Ты не успеваешь на встречу в 17:00 и хочешь перенести её на час позже.",
        prompt="Какой вариант лучше всего подходит?",
        options=(
            ScenarioOption("a", "Lo siento, no llego a las cinco. ¿Podemos vernos a las seis?"),
            ScenarioOption("b", "A las cinco no. Adiós."),
            ScenarioOption("c", "Ayer llegué a las seis."),
        ),
        correct_option_id="a",
        explanation="Ответ вежливо объясняет причину и сразу предлагает конкретное альтернативное время.",
    ),
    InteractionScenario(
        id="es-int-b1-complaint",
        level="B1",
        mode="Медиация",
        title="Сообщить об ошибке в счёте",
        situation="В ресторане в счёт включили блюдо, которое ты не заказывал.",
        prompt="Как вежливо попросить исправить счёт?",
        options=(
            ScenarioOption("a", "Disculpe, creo que hay un error en la cuenta: no pedimos este plato."),
            ScenarioOption("b", "No pago nada, todo está mal."),
            ScenarioOption("c", "La comida fue muy rápida, gracias."),
        ),
        correct_option_id="a",
        explanation="Фраза «Disculpe, creo que hay un error…» спокойно и конкретно указывает на проблему.",
    ),
    InteractionScenario(
        id="es-int-b2-negotiation",
        level="B2",
        mode="Медиация",
        title="Согласовать сроки проекта",
        situation="Клиент просит сдать проект на неделю раньше, но без сокращения объёма это нереалистично.",
        prompt="Какая реплика помогает договориться конструктивно?",
        options=(
            ScenarioOption("a", "Podemos adelantar la entrega si priorizamos las funciones clave en esta fase."),
            ScenarioOption("b", "Es imposible, no podemos hablar de esto."),
            ScenarioOption("c", "Sí, todo estará listo mañana sin cambios."),
        ),
        correct_option_id="a",
        explanation="Конструктивная медиация предлагает реалистичное условие вместо жёсткого отказа или невыполнимого обещания.",
    ),
)

_ES_SEQUENCE = (
    SequenceScenario(
        id="es-seq-a1-hotel",
        level="A1",
        mode="Взаимодействие",
        title="Заселение в отель",
        situation="Ты пришёл на ресепшн отеля в Барселоне.",
        prompt="Расставь шаги диалога в логичном порядке.",
        blocks=(
            SequenceBlock("b1", "Buenas tardes, tengo una reserva a nombre de Marta."),
            SequenceBlock("b2", "Aquí tiene mi pasaporte."),
            SequenceBlock("b3", "Muchas gracias, ¿dónde está el ascensor?"),
        ),
        correct_order=("b1", "b2", "b3"),
        explanation="Сначала приветствие и имя брони, затем документ, и в конце уточняющий вопрос.",
    ),
    SequenceScenario(
        id="es-seq-b1-plan",
        level="B1",
        mode="Взаимодействие",
        title="Договориться о поездке",
        situation="Вы с другом планируете поездку на выходные.",
        prompt="Собери последовательность аргументов и договорённости.",
        blocks=(
            SequenceBlock("b1", "¿Qué te parece si vamos a Valencia el sábado?"),
            SequenceBlock("b2", "Podemos coger el tren temprano para aprovechar el día."),
            SequenceBlock("b3", "Perfecto, entonces compro los billetes esta noche."),
        ),
        correct_order=("b1", "b2", "b3"),
        explanation="Предложение места -> логистика -> подтверждение следующего шага.",
    ),
)

_ES_FREE = (
    FreeProductionScenario(
        id="es-free-a2-invite",
        level="A2",
        mode="Свободный ответ",
        title="Приглашение на ужин",
        situation="Твой коллега недавно переехал в твой город.",
        task="Напиши короткое приглашение на ужин (3–4 предложения): назови день, время и спроси о предпочтениях в еде.",
        checklist=(
            "Указаны день и время.",
            "Есть вежливое приглашение.",
            "Есть вопрос о предпочтениях.",
        ),
    ),
    FreeProductionScenario(
        id="es-free-b2-summary",
        level="B2",
        mode="Медиация",
        title="Краткий итог встречи",
        situation="Коллега пропустил совещание по бюджету.",
        task="Сформулируй в 4–5 предложениях ключевое решение, один открытый риск и следующий шаг.",
        checklist=(
            "Кратко передано главное решение.",
            "Упомянут риск или ограничение.",
            "Указан конкретный следующий шаг.",
        ),
    ),
)

_EN_SPEAKING = (
    SpeakingScenario(
        id="en-spk-a1-intro",
        level="A1",
        title="Introducing yourself at a meetup",
        situation="You are at a local language meetup in London and meet someone new.",
        task="Представься, расскажи, откуда ты и чем занимаешься, и задай собеседнику 2 вопроса.",
        preparation_seconds=45,
        response_seconds=90,
        outline=(
            "Greet the person and say your name and city.",
            "Mention your job or one hobby.",
            "Ask where they are from and what they enjoy doing.",
        ),
        checklist=(
            "Я поздоровался и назвал имя и город.",
            "Я рассказал о работе или хобби.",
            "Я задал 1–2 вопроса собеседнику.",
        ),
        sample_answer="Hi! I'm Alex and I'm from Warsaw. I work in design and I love cycling. Nice to meet you — where are you from, and what do you do?",
    ),
    SpeakingScenario(
        id="en-spk-a2-trip",
        level="A2",
        title="Talking about a recent trip",
        situation="A colleague asks how your last weekend trip went.",
        task="Расскажи, куда ты ездил, что понравилось больше всего и что пошло не по плану.",
        preparation_seconds=45,
        response_seconds=120,
        outline=(
            "Say where you went and who you travelled with.",
            "Describe one highlight using the past tense.",
            "Mention one small surprise and your overall impression.",
        ),
        checklist=(
            "Я использовал Past Simple для описания поездки.",
            "Я назвал главный плюс и одну неожиданность.",
            "Я подвёл итог поездки.",
        ),
        sample_answer="Last weekend I visited Kraków with two friends. The old town looked amazing in the evening, and we found a great local café. Our train back was delayed by an hour, but overall it was a relaxing trip.",
    ),
    SpeakingScenario(
        id="en-spk-b1-worklife",
        level="B1",
        title="Balancing work and personal time",
        situation="During a podcast discussion, the host asks how people can avoid burnout.",
        task="Выскажи мнение: назови две привычки, которые помогают держать баланс, и объясни почему.",
        preparation_seconds=45,
        response_seconds=150,
        outline=(
            "State your main idea clearly.",
            "Give two practical habits with short examples.",
            "Conclude with one realistic tip.",
        ),
        checklist=(
            "Я чётко сформулировал главную мысль.",
            "Я привёл два конкретных примера.",
            "Я сделал связный вывод.",
        ),
        sample_answer="In my view, clear boundaries are essential for avoiding burnout. First, turning off work notifications after six helps your brain switch off. Second, scheduling regular exercise makes it easier to manage stress. Even a short walk after work makes a real difference.",
    ),
    SpeakingScenario(
        id="en-spk-b2-ai",
        level="B2",
        title="Weighing AI tools in education",
        situation="A university panel is debating whether students should use AI assistants for coursework.",
        task="Оцени плюсы и риски использования ИИ в учёбе и предложи понятное правило для студентов.",
        preparation_seconds=45,
        response_seconds=180,
        outline=(
            "Acknowledge one clear benefit of AI tools.",
            "Explain one major risk for learning quality.",
            "Propose a balanced policy with accountability.",
        ),
        checklist=(
            "Я рассмотрел аргументы за и против.",
            "Я использовал связки контраста («however», «whereas», «therefore»).",
            "Я предложил взвешенное правило.",
        ),
        sample_answer="AI assistants can speed up research and give instant feedback on drafts. However, relying on them too heavily can weaken critical thinking and hide gaps in understanding. Therefore, universities should allow AI for brainstorming and editing while requiring students to explain their reasoning orally.",
    ),
)

_EN_CHOICE = (
    InteractionScenario(
        id="en-int-a1-coffee",
        level="A1",
        mode="Взаимодействие",
        title="Ordering at a café",
        situation="You want a medium latte and want to pay by card.",
        prompt="Which response sounds polite and natural?",
        options=(
            ScenarioOption("a", "Could I have a medium latte, please? Can I pay by card?"),
            ScenarioOption("b", "Give me latte now. Card."),
            ScenarioOption("c", "I had a latte yesterday, thank you."),
        ),
        correct_option_id="a",
        explanation="«Could I have…, please?» — естественная вежливая просьба в кафе.",
    ),
    InteractionScenario(
        id="en-int-a2-delay",
        level="A2",
        mode="Взаимодействие",
        title="Letting a teammate know you are late",
        situation="Your bus is stuck in traffic and you will arrive 15 minutes late.",
        prompt="Which message is clearest and most polite?",
        options=(
            ScenarioOption("a", "Sorry, I'm stuck in traffic and will be about 15 minutes late."),
            ScenarioOption("b", "Bus slow. Not coming."),
            ScenarioOption("c", "I am always on time, thanks."),
        ),
        correct_option_id="a",
        explanation="Сообщение извиняется, называет причину и указывает точное время задержки.",
    ),
    InteractionScenario(
        id="en-int-b1-feedback",
        level="B1",
        mode="Медиация",
        title="Giving constructive feedback",
        situation="A colleague's presentation has great data, but the slides have too much text.",
        prompt="Which reply is constructive and diplomatic?",
        options=(
            ScenarioOption("a", "The data is really strong; trimming the text on each slide would make it even easier to follow."),
            ScenarioOption("b", "Your slides are unreadable, redo everything."),
            ScenarioOption("c", "Everything is perfect, don't change a thing."),
        ),
        correct_option_id="a",
        explanation="Конструктивный фидбэк отмечает сильную сторону и даёт конкретное, выполнимое улучшение.",
    ),
    InteractionScenario(
        id="en-int-b2-scope",
        level="B2",
        mode="Медиация",
        title="Negotiating project scope",
        situation="A stakeholder adds two new features right before launch.",
        prompt="Which response protects quality while staying collaborative?",
        options=(
            ScenarioOption("a", "We can include those features in phase two, or adjust the launch date if they are essential for day one."),
            ScenarioOption("b", "No, stop asking for changes."),
            ScenarioOption("c", "Sure, we'll add everything tonight without testing."),
        ),
        correct_option_id="a",
        explanation="Реплика честно показывает компромисс между объёмом и сроками и сохраняет рабочий тон.",
    ),
)

_EN_SEQUENCE = (
    SequenceScenario(
        id="en-seq-a1-directions",
        level="A1",
        mode="Взаимодействие",
        title="Asking for directions",
        situation="You are looking for the central train station.",
        prompt="Put the conversation steps in the natural order.",
        blocks=(
            SequenceBlock("b1", "Excuse me, could you tell me how to get to the train station?"),
            SequenceBlock("b2", "Go straight ahead and turn left at the traffic lights."),
            SequenceBlock("b3", "Thanks a lot, I really appreciate it!"),
        ),
        correct_order=("b1", "b2", "b3"),
        explanation="Вежливый вопрос -> направление -> благодарность.",
    ),
    SequenceScenario(
        id="en-seq-b1-meeting",
        level="B1",
        mode="Взаимодействие",
        title="Wrapping up a team call",
        situation="You are closing a short project sync with your team.",
        prompt="Arrange the closing statements logically.",
        blocks=(
            SequenceBlock("b1", "To sum up, we agreed to ship the prototype on Thursday."),
            SequenceBlock("b2", "Alex will send the updated timeline by tomorrow morning."),
            SequenceBlock("b3", "Let's check in again on Friday to review the feedback."),
        ),
        correct_order=("b1", "b2", "b3"),
        explanation="Итог решения -> ответственный и срок -> следующая точка контроля.",
    ),
)

_EN_FREE = (
    FreeProductionScenario(
        id="en-free-a2-email",
        level="A2",
        mode="Свободный ответ",
        title="Confirming a doctor's appointment",
        situation="You need to confirm your appointment and ask whether to bring any documents.",
        task="Write a short message (3-4 sentences) confirming the date and asking one practical question.",
        checklist=(
            "The appointment date/time is confirmed.",
            "The tone is polite.",
            "There is one clear follow-up question.",
        ),
    ),
    FreeProductionScenario(
        id="en-free-b2-memo",
        level="B2",
        mode="Медиация",
        title="Summarizing two options for a client",
        situation="Your team compared two hosting providers: one cheaper, one faster with stronger support.",
        task="Write 4-5 sentences comparing both options objectively and recommending one with a brief reason.",
        checklist=(
            "Both options are compared fairly.",
            "The trade-off is stated clearly.",
            "A reasoned recommendation is included.",
        ),
    ),
)

_IT_SPEAKING = (
    SpeakingScenario(
        id="it-spk-a1-bar",
        level="A1",
        title="Заказ в баре и знакомство",
        situation="Sei in un bar a Bologna e parli con una persona nuova del tuo corso.",
        task="Поздоровайся, закажи кофе и круассан, представься и спроси собеседника, откуда он.",
        preparation_seconds=45,
        response_seconds=90,
        outline=(
            "Поздоровайся и вежливо закажи («Vorrei un caffè…»).",
            "Назови своё имя и город.",
            "Задай простой вопрос собеседнику.",
        ),
        checklist=(
            "Я использовал вежливую формулу «Vorrei…».",
            "Я представился и назвал город.",
            "Я задал вопрос собеседнику.",
        ),
        sample_answer="Buongiorno! Vorrei un cappuccino e un cornetto, per favore. Piacere, mi chiamo Luca e vengo da Varsavia. E tu di dove sei?",
    ),
    SpeakingScenario(
        id="it-spk-a2-weekend",
        level="A2",
        title="Рассказ о выходных",
        situation="Un amico ti chiede come hai passato il fine settimana.",
        task="Расскажи о двух событиях прошлых выходных в passato prossimo и предложи встретиться.",
        preparation_seconds=45,
        response_seconds=120,
        outline=(
            "Назови, куда ты ходил и с кем.",
            "Опиши, что тебе понравилось.",
            "Предложи план на следующие выходные.",
        ),
        checklist=(
            "Я правильно использовал passato prossimo.",
            "Я поделился впечатлением.",
            "Я предложил конкретную встречу.",
        ),
        sample_answer="Lo scorso fine settimana sono andato al museo con alcuni amici e poi abbiamo cenato insieme. Mi è piaciuto molto passare del tempo in centro. Ci vediamo sabato per un aperitivo?",
    ),
    SpeakingScenario(
        id="it-spk-b1-work",
        level="B1",
        title="Мнение об удалённой работе",
        situation="Con i colleghi discutete i vantaggi e i limiti del lavoro da casa.",
        task="Выскажи своё мнение: приведи один плюс, один минус и предложи сбалансированный формат.",
        preparation_seconds=45,
        response_seconds=150,
        outline=(
            "Начни с «Secondo me…».",
            "Назови один плюс и один минус.",
            "Предложи гибридное решение.",
        ),
        checklist=(
            "Я чётко сформулировал позицию.",
            "Я привёл плюс и минус.",
            "Я предложил компромисс.",
        ),
        sample_answer="Secondo me, lavorare da casa permette di risparmiare tempo negli spostamenti e organizzare meglio la giornata. Tuttavia, a lungo andare si sente la mancanza del confronto diretto. Per questo preferisco un modello ibrido.",
    ),
    SpeakingScenario(
        id="it-spk-b2-tourism",
        level="B2",
        title="Аргументация: устойчивый туризм",
        situation="Un comune italiano valuta come gestire il grande numero di turisti in alta stagione.",
        task="Сопоставь пользу для экономики и нагрузку на жителей, затем предложи реалистичную меру.",
        preparation_seconds=45,
        response_seconds=180,
        outline=(
            "Отметь экономическую пользу туризма.",
            "Опиши проблему для местных жителей.",
            "Предложи конкретное решение с условием.",
        ),
        checklist=(
            "Я сопоставил две стороны вопроса.",
            "Я использовал связки контраста и вывода («tuttavia», «quindi»).",
            "Я сформулировал взвешенный вывод.",
        ),
        sample_answer="Il turismo porta risorse importanti alle attività locali e crea lavoro. Tuttavia, nei mesi estivi rende difficili gli spostamenti e aumenta il costo degli affitti per i residenti. Quindi conviene incentivare le visite fuori stagione e prenotare gli ingressi nei luoghi più affollati.",
    ),
)

_IT_CHOICE = (
    InteractionScenario(
        id="it-int-a1-ticket",
        level="A1",
        mode="Взаимодействие",
        title="Купить билет на поезд",
        situation="На вокзале ты хочешь купить билет до Милана в одну сторону.",
        prompt="Какая реплика звучит естественно и вежливо?",
        options=(
            ScenarioOption("a", "Buongiorno, vorrei un biglietto di sola andata per Milano, per favore."),
            ScenarioOption("b", "Ciao, treno Milano adesso."),
            ScenarioOption("c", "Arrivederci, grazie mille."),
        ),
        correct_option_id="a",
        explanation="«Vorrei un biglietto di sola andata per…» — вежливая и точная формула на вокзале.",
    ),
    InteractionScenario(
        id="it-int-a2-reschedule",
        level="A2",
        mode="Взаимодействие",
        title="Перенести встречу",
        situation="Ты не успеваешь на встречу в 18:00 и хочешь перенести её на завтра.",
        prompt="Какой ответ лучше всего подходит?",
        options=(
            ScenarioOption("a", "Mi dispiace, oggi non riesco ad arrivare alle sei. Possiamo vederci domani?"),
            ScenarioOption("b", "Oggi no. Ciao."),
            ScenarioOption("c", "Ieri sono arrivato alle sei."),
        ),
        correct_option_id="a",
        explanation="Ответ вежливо извиняется, объясняет ситуацию и предлагает альтернативу.",
    ),
    InteractionScenario(
        id="it-int-b1-hotel",
        level="B1",
        mode="Медиация",
        title="Сообщить о проблеме в номере",
        situation="В номере отеля не работает кондиционер.",
        prompt="Как вежливо попросить помощь на ресепшне?",
        options=(
            ScenarioOption("a", "Mi scusi, nella mia camera l'aria condizionata non funziona. Potreste controllare?"),
            ScenarioOption("b", "Questa camera è terribile, me ne vado."),
            ScenarioOption("c", "La colazione era molto buona, grazie."),
        ),
        correct_option_id="a",
        explanation="Вежливое обращение + точное описание проблемы + конкретная просьба.",
    ),
    InteractionScenario(
        id="it-int-b2-proposal",
        level="B2",
        mode="Медиация",
        title="Согласовать сроки с командой",
        situation="Команда не успевает завершить все задачи к пятнице без потери качества.",
        prompt="Какая реплика помогает принять конструктивное решение?",
        options=(
            ScenarioOption("a", "Possiamo rispettare la scadenza di venerdì se diamo priorità alle attività essenziali e rimandiamo il resto alla prossima settimana."),
            ScenarioOption("b", "Non possiamo fare niente, decidete voi."),
            ScenarioOption("c", "Va bene tutto, consegniamo senza controllare."),
        ),
        correct_option_id="a",
        explanation="Конструктивное предложение расставляет приоритеты и сохраняет качество работы.",
    ),
)

_IT_SEQUENCE = (
    SequenceScenario(
        id="it-seq-a1-restaurant",
        level="A1",
        mode="Взаимодействие",
        title="В ресторане",
        situation="Ты пришёл поужинать в тратторию.",
        prompt="Расставь шаги диалога по порядку.",
        blocks=(
            SequenceBlock("b1", "Buonasera, avete un tavolo per due persone?"),
            SequenceBlock("b2", "Vorrei la pasta al pomodoro e un'acqua naturale."),
            SequenceBlock("b3", "Possiamo avere il conto, per favore?"),
        ),
        correct_order=("b1", "b2", "b3"),
        explanation="Столик -> заказ блюд -> счёт.",
    ),
    SequenceScenario(
        id="it-seq-b1-trip",
        level="B1",
        mode="Взаимодействие",
        title="Организация поездки",
        situation="Вы с другом планируете поездку на выходные во Флоренцию.",
        prompt="Собери шаги договорённости в логичном порядке.",
        blocks=(
            SequenceBlock("b1", "Che ne dici di andare a Firenze questo fine settimana?"),
            SequenceBlock("b2", "Se prendiamo il treno presto, abbiamo tutta la giornata libera."),
            SequenceBlock("b3", "Perfetto, allora prenoto i biglietti stasera."),
        ),
        correct_order=("b1", "b2", "b3"),
        explanation="Идея -> план логистики -> подтверждение действия.",
    ),
)

_IT_FREE = (
    FreeProductionScenario(
        id="it-free-a2-invite",
        level="A2",
        mode="Свободный ответ",
        title="Приглашение на кофе",
        situation="Ты хочешь пригласить нового коллегу на кофе после работы.",
        task="Напиши 3–4 предложения: предложи день, место и уточни, удобно ли время.",
        checklist=(
            "Указаны день и время.",
            "Вежливый и дружелюбный тон.",
            "Есть вопрос о том, удобно ли собеседнику.",
        ),
    ),
    FreeProductionScenario(
        id="it-free-b2-summary",
        level="B2",
        mode="Медиация",
        title="Итог обсуждения для коллеги",
        situation="Коллега пропустил созвон по запуску проекта.",
        task="Передай в 4–5 предложениях главное решение, один открытый вопрос и следующий шаг.",
        checklist=(
            "Сформулировано ключевое решение.",
            "Отмечен открытый вопрос или риск.",
            "Указан следующий шаг.",
        ),
    ),
)

_COURSE_DATA = {
    "es": (_ES_SPEAKING, _ES_CHOICE, _ES_SEQUENCE, _ES_FREE),
    "en": (_EN_SPEAKING, _EN_CHOICE, _EN_SEQUENCE, _EN_FREE),
    "it-pilot": (_IT_SPEAKING, _IT_CHOICE, _IT_SEQUENCE, _IT_FREE),
}


def course_interaction_bundle(course_code: str):
    """Return (speaking, choice, sequence, free, lang_code) for ES/EN/IT."""
    speaking, choice, sequence, free = _COURSE_DATA.get(course_code, ((), (), (), ()))
    return speaking, choice, sequence, free, COURSE_SPEAKING_LANG.get(course_code, "pl")


def validate_course_answer(course_code: str, scenario_id: str, option_id: str):
    _, choice, _, _ = _COURSE_DATA.get(course_code, ((), (), (), ()))
    scenario = next((item for item in choice if item.id == scenario_id), None)
    if scenario is None:
        raise ValueError("Сценарий не найден.")
    option_ids = {opt.id for opt in scenario.options}
    if option_id not in option_ids:
        raise ValueError("Выберите один из предложенных ответов.")
    return scenario, option_id == scenario.correct_option_id


def validate_course_sequence_answer(course_code: str, scenario_id: str, submitted_order: tuple[str, ...]):
    _, _, sequence, _ = _COURSE_DATA.get(course_code, ((), (), (), ()))
    scenario = next((item for item in sequence if item.id == scenario_id), None)
    if scenario is None:
        raise ValueError("Сценарий не найден.")
    valid_ids = {block.id for block in scenario.blocks}
    if len(submitted_order) != len(scenario.correct_order) or set(submitted_order) != valid_ids:
        raise ValueError("Выберите каждый блок ровно один раз.")
    return scenario, submitted_order == scenario.correct_order
