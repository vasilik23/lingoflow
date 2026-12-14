# Выполненные работы: веб-аудит 11 декабря 2026

[Общий архив](completed-work.md) · [План веб-приёмки](../README.md#план-работ)

Релизы на вебе и мобильном вебе 11–12 декабря. Нативные сборки не менялись.

| Завершено | Подтверждение и границы |
| --- | --- |
| Испанское повторное подтверждение сохраняет маршрут; единое правило no-store для приватного HTML; безопаснее настройки запуска и входа; экспорт не зависит от флага записи; CSP в режиме отчётности | [#706](https://github.com/vasilik23/lingoflow/pull/706) · [#707](https://github.com/vasilik23/lingoflow/pull/707) · [#708](https://github.com/vasilik23/lingoflow/pull/708) · [#709](https://github.com/vasilik23/lingoflow/pull/709). Регистрация и повторное письмо проверены синтетически, без отправки реальных писем. [Локальный прогон восстановления PostgreSQL](backup-restore-synthetic.md) не заменяет приёмку свежей производственной копии. |
| Предсказуемая «Практика», общие настройки, выбор курса из «Сегодня», итальянский A1 по темам и возврат в ту же тему, честные подписи прогресса, испанская самопроверка письма, первый маршрут в демо | [#710](https://github.com/vasilik23/lingoflow/pull/710) · [#711](https://github.com/vasilik23/lingoflow/pull/711) · [#715](https://github.com/vasilik23/lingoflow/pull/715) · [#717](https://github.com/vasilik23/lingoflow/pull/717) · [#719](https://github.com/vasilik23/lingoflow/pull/719). Проверялись веб-маршруты PL/ES/IT с тестовыми данными; завершение задания не считается доказательством уровня. |
| Сводка учебных вех 1-го и 7-го дня, поиск по активному курсу, обратная связь в словах, отложенная практика A2/B1 | [#720](https://github.com/vasilik23/lingoflow/pull/720) · [#721](https://github.com/vasilik23/lingoflow/pull/721) · [#726](https://github.com/vasilik23/lingoflow/pull/726) · [#727](https://github.com/vasilik23/lingoflow/pull/727). Отчёт проверен на синтетических событиях, не на реальных учениках. |
| Общие роли интерфейса и фокус после ответа; доступные имена, 200% текст, компактные варианты PL/ES/IT, предупреждение при несохранённом ответе ES | [#725](https://github.com/vasilik23/lingoflow/pull/725) · [#728](https://github.com/vasilik23/lingoflow/pull/728) · [#729](https://github.com/vasilik23/lingoflow/pull/729) · [#730](https://github.com/vasilik23/lingoflow/pull/730). Локальный Chromium: 320/390/1440 px, RU/PL/EN, обе темы, проверка клавиатуры и ограниченная выборка axe. Точные CI, Preview и канонические прод-релизы подтверждены. |

[Актуальные проверки перед запуском](../README.md#план-работ) ведутся в README.
