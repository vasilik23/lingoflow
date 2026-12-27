# LingoFlow — 5-ролевой аудит (Designer, PO, User, QA, Architect)

- **Дата:** 27 декабря 2026 г.
- **Срез кода:** `main @ fedaf196`
- **Среда и метод:** Статический аудит исходного кода Django/HTMX (`backend/polskiflow/`, `backend/templates/`, `supabase/migrations/`, `docs/`, `README.md`) + локальный замер cold start Python (`tracemalloc`).
- **Локали / ширины / темы в охвате:** RU / EN / PL, 320–1440 CSS px, light / dark.
- **Непроверенные границы (требуют ручной или device-приёмки):** физический iOS Safari / VoiceOver / TalkBack, реальный микрофон, установка PWA, нагрузочные метрики прод-инстансов Vercel/Supabase, live Stripe webhook.

---

## Сводка по приоритетам

- **P0 (1 находка):** регрессия в SQL-миграции `apply_study_lesson_action()` (ломает интервальный повтор `es` и оставляет `pl`-тренажёры заблокированными в `study_review_store.py`).
- **P1 (17 находок):** баги поиска (`[:limit]` до фильтра и `A1` вместо уровня профиля), перезапись уровня при смене языка, игнорирование уровня на `Today` для EN/IT, регрессия скрытия 6 тренажёров на «Практике» при `unavailable`, пропавшая кнопка демо на `/login/`, поломка ширины `<h1>` в шапке на 320px (`.toolbar-course-pill`), невалидная `var(--border)` в таблице `privacy.html`, сломанный `:focus-visible` у `.reader-word.selected`, двойной `<h1>` на `/privacy/`, самоссылающийся `aria-labelledby` в `spanish_history.html`, расхождение UTC/локальных дат в `history`, непереведённые новые строки EN/PL и грубые машинные переводы в `i18n-en.js`, отсутствие `en` в `learning_funnel.py`, баг Stripe webhook в `billing.py`, разрыв цикла `Practice/Words → Progress`, неработающие напоминания/цель дня в `es`/`en`/`it-pilot`, архитектурный долг (3 движка, 191 модуль на cold start, 7 HTTP-запросов в 6 этапов на `/history/`, 3 механизма i18n).
- **P2 (15 находок):** пропавший уровень в `.toolbar-course-pill` на части страниц, схлопывание `<details>` после закладки на `/course/`, потеря `?from=words` на 2-м раунде «Пар» и `?from=practice` в фильтрах чтения, 100%-навык как «слабый» в `course_skills`, удаление черновика при 503, `en+en` карточки на русском, перезагрузка страницы при сохранении слова в `reader.html`, перехват `a.back-button` (`history.back()`), отсутствие переключателя языка на `/login/`, отсутствие `entitlement`-проверок `has_pro_plan()`, отсутствие синхронизации уровня `it-pilot`/`en` в БД, шеврон `<details class="topic-card">` и уровни заголовков.
- **P3 (7 находок):** `viewport-fit=cover`, 4px-щели у `.app-toolbar::before`, `aria-current="page"`, дедупликация `question_ids` / double-submit на `/feedback/`, переключатель уровней в `reading/library.html`, кнопка «Сегодня» в `package_lesson.html`, устаревшие формулировки в `/terms/`, `study_mode.py`, `README.md`, `docs/human-checklist.md`.

---

## P0 — Блокер данных / прод-отказ

### ARCH-01 · P0 · `bug` · Регрессия в миграции `20261226231000_allow_polish_in_study_lesson_state.sql` + блокировка `pl` в `study_review_store.py`
- **Роль:** Architect · **Уверенность:** высокая
- **Сценарий / файлы:** `supabase/migrations/20261226231000_allow_polish_in_study_lesson_state.sql:10-70`, `supabase/migrations/20261206101905_spanish_review_spacing.sql`, `backend/polskiflow/study_review_store.py:183`, `backend/polskiflow/practice_drills.py:259-268`.
- **Воспроизведение / факт:** Миграция `20261226231000` сделала `create or replace function public.apply_study_lesson_action(...)` поверх старой версии, удалив `'review_recalled'` и `'review_hard'` из допустимых `p_action` и откатив интервалы `3/7/14` дней к `p_today + 1`. При `SPANISH_SPACED_REVIEW_ENABLED=true` запросы из `spanish_pilot.py:534,751` и `spanish_reading_vocab.py:113` падают в PostgreSQL с `invalid_parameter_value` → **HTTP 503**. Одновременно `study_review_store.py:183` всё ещё содержит `and language.split("-", 1)[0] != "pl"`, поэтому `record_drill_completion` для польского молча возвращает `False`.
- **Влияние:** Сломан интервальный повтор испанского в production и не работает запись польских тренажёров/колод в `study_lesson_state`.
- **Критерий приёмки:** Выпущена новая упорядоченная SQL-миграция, объединяющая `pl` и `review_recalled`/`review_hard` (`3/7/14` дней); убрана блокировка `pl` в `study_review_store.py:183`; добавлен регрессионный тест.

---

## P1 — Критические баги UX, логики, локализации, доступности и архитектуры

### QA-01 / USR-05 · P1 · `bug` · Фильтр и сортировка по уровню в `/search/` применяются после среза `[:12]`
- **Роль:** QA, User · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/catalog_search.py:53-107`.
- **Факт:** ORM-запросы (`Topic`, `Lesson`, `ReadingText`) и `_search_word_decks` сначала обрезают выборку до 12 записей в порядке `A1 → C2`, а потом фильтруют/сортируют по `level_filter` / `preferred_level` в Python. При >12 совпадениях на A1–B1 фильтр `?level=B2` возвращает 0 результатов.
- **Критерий приёмки:** `level_filter` применяется до `[:limit]`; при `preferred_level` сначала выбираются записи целевого уровня; добавлен тест в `test_search.py`.

### QA-02 · P1 · `bug` · Поиск всегда ранжирует `A1` вместо уровня профиля пользователя
- **Роль:** QA, User · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/search_views.py:36`, `backend/polskiflow/auth_views.py:580-592`.
- **Факт:** `select_cefr_level(request, "A1")` без `?level=` всегда возвращает `"A1"`, не читая уровень из профиля (`load_profile_level`).
- **Критерий приёмки:** `preferred_level` берётся из профиля пользователя; покрыто тестом.

### USR-01 · P1 · `bug` · Переключение языка на `/profile/study-language/` перезаписывает уровень целевого курса
- **Роль:** User · **Уверенность:** высокая
- **Файлы:** `backend/templates/study_language_preferences.html:21-28,36-56`, `backend/polskiflow/auth_views.py:1150-1220`.
- **Факт:** При смене `<select name="study_language">` (например, с PL B2 на ES) JS `sync()` оставляет в `<select name="level">` уровень предыдущего курса (`B2`), и POST безусловно перезаписывает уровень целевого курса.
- **Критерий приёмки:** Шаблон знает сохранённые уровни всех курсов (`data-course-levels`) и при переключении языка подставляет уровень выбранного курса.

### USR-02 · P1 · `bug` · На «Сегодня» и «Курсе» для EN/IT следующий урок всегда берётся с A1, игнорируя выбранный уровень (B1/B2)
- **Роль:** User · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/package_course_views.py:438-445,530-532`, `backend/templates/partials/package/package_today.html:14-24`.
- **Факт:** Прогресс считается по `display_level`, но `course.next_id(done, web=True)` всегда берёт первый невыполненный урок с начала курса (A1).
- **Критерий приёмки:** `next_id` сначала ищет невыполненный урок в `selected_course_level`, и только при завершении уровня переходит дальше.

### PO-04 · P1 · `bug` · Регрессия: 6 быстрых тренажёров исчезают с «Практики» EN/IT при `unavailable`
- **Роль:** PO · **Уверенность:** высокая
- **Файлы:** `backend/templates/package_course.html:60-65`.
- **Факт:** `package_practice.html` снова оказался внутри `{% if not unavailable %}` — при кратковременной недоступности Supabase практика EN/IT пропадает.
- **Критерий приёмки:** `package_practice.html` рендерится при `surface == "practice"` независимо от `unavailable`; добавлен тест.

### PO-06 / USR-03 · P1 · `bug` · Гость на `/` и `/login/` не видит кнопку «Попробовать без регистрации»
- **Роль:** PO, User · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/auth_views.py:648-660`, `backend/templates/auth/form.html:46-63`.
- **Факт:** `login_view` передаёт `guest_demo_url`, но `auth-entry-footer` в `auth/form.html` находится внутри `{% else %}` (`mode == "register"`), поэтому на `/login/` и `/` гостевое демо скрыто.
- **Критерий приёмки:** Кнопка «Попробовать без регистрации» отображается и на `/login/`, и на `/register/`.

### QA-03 · P1 · `bug` · Рассинхронизация часовых поясов `plan_date` (UTC) vs `insights.activity` (OS `date.today()`) vs `record_drill_completion` (`timezone.localdate()`)
- **Роль:** QA · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/progress_store.py:248,370,396,567`, `backend/polskiflow/history_views.py:84-85`, `backend/polskiflow/domain/learning_insights.py:17`, `backend/polskiflow/domain/weekly_review.py:7`, `backend/polskiflow/domain/progress_overview.py:30`, `backend/polskiflow/practice_drills.py:267`.
- **Факт:** В 00:00–01:59 по `Europe/Warsaw` график активности и журнал «Завершённые занятия» расходятся на 1 день из-за смешения `_utc_today()`, `date.today()` и `timezone.localdate()`.
- **Критерий приёмки:** Единая опорная дата (`timezone.localdate()` в `APP_TIME_ZONE`) во всех расчётах прогресса и журнала; добавлен тест на границе полуночи.

### QA-04 / USR-04 · P1 · `bug` · Непереведённые новые строки EN/PL (PR #859/#861) и грубые машинные переводы в `i18n-en.js`
- **Роль:** QA, User · **Уверенность:** высокая
- **Файлы:** `backend/templates/privacy.html:32,51-67`, `backend/polskiflow/course_skills_views.py:62-66`, `backend/templates/b1_training_run.html:16`, `backend/templates/interaction.html:150`, `backend/templates/lessons/page.html:57`, `backend/polskiflow/learning/static/polskiflow/i18n-en.js:46,126,141,145,176,189,207,224,244`, `i18n-runtime-en.js:2`.
- **Факт:** Новые строки `privacy.html` (серверный рендер без JS-перевода), динамический f-string `weakest_reason` в `course_skills_views.py`, и строки PR #861 отсутствуют в `django.po` → рендерятся на русском в EN/PL. В `i18n-en.js` остаются переводы с противоположным смыслом (`"Email не указан": "Email indicated"`, `"Записать устный ответ": "Write down an oral response"`, `"Вернуться ко входу": "Back to the entrance"`).
- **Критерий приёмки:** Все новые строки переведены в `en`/`pl` `.po`, `weakest_reason` переведён через `gettext`/`blocktranslate`, машинные ошибки в EN исправлены, каталоги пересобраны.

### DES-01 · P1 · `bug` · `.toolbar-course-pill` сжимает `<h1>` до ~68px на 320px и имеет высоту 34px (< 44px)
- **Роль:** Designer · **Уверенность:** высокая
- **Файлы:** `backend/templates/base.html:76-89`, `backend/polskiflow/learning/static/polskiflow/app.css:1900-1956`.
- **Факт:** На 320px `.toolbar-actions` занимает ~166px, оставляя на `<h1>` ~68px — заголовки «Прогресс и история» рвутся посреди слов на 3–4 строки (`overflow-wrap: anywhere`). Высота pill `34px` ниже тач-таргета 44px; `.toolbar-course-chip*` — мёртвый CSS.
- **Критерий приёмки:** На 320–375px `<h1>` занимает 1–2 строки без посимвольного разрыва; тач-зона pill ≥ 44px; мёртвый CSS удалён.

### DES-02 · P1 · `bug` · Таблица в `privacy.html` использует несуществующую `var(--border)` и 16 инлайн-стилей
- **Роль:** Designer · **Уверенность:** высокая
- **Файлы:** `backend/templates/privacy.html:50-66`.
- **Факт:** В `app.css` токен границ называется `--line`, поэтому `border-bottom: 1px solid var(--border)` невалиден — таблица без разделителей; отсутствуют `scope="col"` и `<caption>`/`aria-label`.
- **Критерий приёмки:** Инлайн-стили вынесены в классы в `compact-pages.css` с `var(--line)`, добавлены `scope="col"` и `<caption>`/`aria-label`.

### DES-03 · P1 · `bug` · Самоссылающийся `aria-labelledby` в `spanish_history.html`
- **Роль:** Designer · **Уверенность:** высокая
- **Файлы:** `backend/templates/spanish_history.html:42`.
- **Факт:** `<section ... id="spanish-history-title" aria-labelledby="spanish-history-title">` заставляет скринридер озвучивать весь журнал как имя секции (WCAG 4.1.2).
- **Критерий приёмки:** Заменено на `aria-label="{% translate 'Завершённые занятия' %}"`.

### DES-04 · P1 · `bug` · `.reader-word.selected` перебивает `:focus-visible` и не обновляет `aria-pressed`
- **Роль:** Designer · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/learning/static/polskiflow/app.css:91,603-604`, `backend/templates/reading/reader.html:44,142,150-152`.
- **Факт:** Специфичность `0,2,0` у `.reader-word.selected` перебивает `:where(...):focus-visible` (`0,1,0`), убирая 3px фокус-кольцо (WCAG 2.4.7).
- **Критерий приёмки:** Явный `.reader-word:focus-visible { outline: 3px solid var(--focus); outline-offset: 3px; }` и переключение `aria-pressed`.

### DES-05 · P1 · `bug` · Двойной `<h1>` на `/privacy/` для авторизованного пользователя
- **Роль:** Designer · **Уверенность:** высокая
- **Файлы:** `backend/templates/privacy.html:4,17`.
- **Факт:** `<h1>Приватность</h1>` в `.app-toolbar` и `<h1>Приватность и данные</h1>` в теле страницы (WCAG 1.3.1).
- **Критерий приёмки:** Один `<h1>` на странице при `request.supabase_user`.

### PO-01 · P1 · `bug` · Завершения быстрых тренажёров и колод не видны в серии/журнале `pl`/`es` и в месячном обзоре `en`/`it-pilot`
- **Роль:** PO · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/practice_drills.py:255-268`, `history_views.py:93-154`, `package_course_views.py:490-496,526-544`.
- **Критерий приёмки:** `drill-*` и `word-*` учитываются в серии и журнале всех 4 курсов.

### PO-02 · P1 · `bug` · «Цель дня» и «Напоминания» из `/settings/` не работают в `es`, `it-pilot` и `en`
- **Роль:** PO, User · **Уверенность:** высокая
- **Файлы:** `backend/templates/settings.html:12-17,49-69`, `home.html:10-15,141`, `study_mode_home.html`, `package_course.html`.
- **Критерий приёмки:** Либо `browser-reminders.js` и цель дня подключены на `Today` для всех 4 курсов, либо в `/settings/` честно показано ограничение по курсу.

### PO-03 · P1 · `bug` · Курс `en` отсутствует в аналитике воронки `learning_funnel.py`
- **Роль:** PO · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/learning_funnel.py:17`, `package_course_views.py:63-66`, `package_course.html:13-16`.
- **Критерий приёмки:** `"en"` добавлен в `_COURSES`, RPC и маркеры `package_course.html`.

### ARCH-02 · P1 · `bug` · Stripe webhook не обновляет/не отменяет подписку Pro (`billing.py`)
- **Роль:** Architect · **Уверенность:** высокая
- **Файлы:** `backend/polskiflow/billing.py:66-75,187-200`.
- **Факт:** `create_stripe_checkout_session` не передаёт `subscription_data[metadata][user_id]`, поэтому `customer.subscription.updated/deleted` не находят `user_id` и молча возвращают `200`, оставляя Pro активным навсегда.
- **Критерий приёмки:** Передаётся `subscription_data[metadata][user_id]` + fallback по `provider_subscription_id` + `supabase_urlopen`.

### ARCH-03 / ARCH-04 / ARCH-06 / ARCH-07 / ARCH-09 · P1 · `improvement` · Системный архитектурный долг
- **ARCH-03 (`gap`):** 4 разных хранилища выбора курса и уровня (БД vs Auth metadata vs cookies); `it-pilot` и уровень `en` только в cookies (`package_level.py`, `italian_pilot.py`).
- **ARCH-04 (`improvement`):** 3 несовместимых движка курсов, God-file `auth_views.py` (2 029 строк), 44 хардкод-роута ES в `urls.py`, перехват в `StudyModeMiddleware`.
- **ARCH-06 (`improvement`):** Cold start на Vercel жадно импортирует **191 модуль** и >1.1 MB Python-данных (~4.07s с `tracemalloc`, 33.3 MB RAM baseline) до первого запроса; `CONN_MAX_AGE=0`.
- **ARCH-07 (`improvement`):** `/history/` делает **7 HTTP-запросов к Supabase в 6 последовательных этапов** (300–600ms RTT); `/course/` — 4 запроса в 2 этапа.
- **ARCH-09 (`improvement`):** 3 параллельных механизма i18n (`.po/.mo` ~38K строк + `ui_text` regex-фильтр + 44 Python-модуля с `_COPY`).

---

## P2 — Средние дефекты, UX-трение и пробелы тестов

- **QA-05 / DES-08 / USR-09 (`bug`):** `.toolbar-course-pill` не показывает уровень на `/practice/`, `/search/`, `/reading/`, `es`/`it-pilot`/`en` и искажает C1/C2 на `/words/`; разные `<h1>` для «Курса» и дублирование бейджа курса.
- **QA-06 (`bug`):** На `/course/` неактивная тема `<details>` схлопывается после добавления урока в закладки или перехода по `#topic-<id>`.
- **QA-07 / USR-11 (`bug`):** В «Парах» `?from=words` теряется на кнопке «Ещё раунд», подпись «Назад» всегда «Практика», а в shadowing кнопка перезапуска показывает «Старт» вместо «Заново».
- **QA-08 (`bug`):** `/reading/?from=practice` сбрасывает `from=practice` при фильтрации и открытии текста.
- **QA-09 (`bug`):** `course_skills_views.py` помечает 100%-навык как «слабый» и превращает результаты старше 30 дней в `100%`.
- **QA-10 / USR-06 (`bug`):** При HTTP 503 от Supabase: `lesson_views._complete` удаляет черновик до проверки `saved`, `package_lesson.html` не показывает ошибку, закладки и быстрые тренажёры молча игнорируют сбой, `dictionary_practice` чистит сессию до сохранения.
- **PO-05 / USR-07 (`bug`):** При EN-интерфейсе в курсе `en` карточки слов и «Пары» показывают русский перевод.
- **USR-08 (`bug`):** Сохранение слова в `reader.html` делает полную перезагрузку страницы, обрывая аудио и скролл (хотя backend уже поддерживает `HX-Request`).
- **USR-10 (`bug`):** Глобальный `a.back-button` (`window.history.back()`) в `base.html:174-187` отбрасывает в предыдущий урок/колоду вместо целевого `href` при цепочке «Следующий урок/тема».
- **USR-12 (`gap`):** На `/login/` и `/register/` нет переключателя языка интерфейса RU/EN/PL.
- **USR-13 (`improvement`):** В словаре `mastered_count = total - due` завышает «Освоено», при `due == 0` скрывается тренировка, удаление слова без подтверждения.
- **PO-07 / PO-08 / PO-09 / PO-10 (`gap`):** Расхождение обещаний `/pricing/` с паритетом курсов; отсутствие проверок `has_pro_plan()`; UTM не сведены с `learning_funnel`.
- **DES-06 / DES-07 / DES-09 (`improvement`):** `<details class="topic-card">` без шеврона и с `progressbar` внутри `<summary>`; пропуски `h2→h4` в `package_topics.html` и `history.html`; `.word-topic-chip` 40px (< 44px) и `var(--primary-ink)`.
- **ARCH-05 / ARCH-08 (`improvement`):** Дублирование PL-миграций (132 Django vs 153 Supabase SQL); 1.4 MB неиспользуемых `i18n-{en,pl}.js` в `static/`.
- **QA-12 (`gap`):** Новые фичи PR #859, #860, #861 и отказоустойчивость 503 не покрыты автотестами.

---

## P3 — Полировка и документация

- **DES-10:** `viewport-fit=cover` в `base.html`, 4px-щели у `.app-toolbar::before`, `aria-current="page"` в `.app-nav`.
- **QA-11:** Дедупликация/лимит `question_ids` в быстрых тренажёрах и защита от двойного клика на `/feedback/`. *(Open-redirect и XSS проверены — чисто.)*
- **USR-15 / USR-16 / USR-17:** Переключатель уровней `A1–C2` в `reading/library.html`; вторичная кнопка «Сегодня» в `package_lesson.html`; формулировка «Первый шаг из одного» в `onboarding.html`.
- **PO-11 / PO-12:** Добавить `en` в `/terms/`, `B2` в `study_mode.py:level_invalid`, синхронизировать `README.md` (убрать «не добавляем четвёртый язык» и дубли «Курса») и обновить статус `H-04` в `docs/human-checklist.md`.
