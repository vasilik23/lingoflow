# ИИ-письмо · четвёртый кандидат 8 декабря 2026 (`AILIVE-27-03`)

Четвёртый кандидат проверялся строго в защищённом Vercel Preview (commit
`a38ef1301c6276d9e26098145b8e44ef4e052d4d`, draft [PR #593](https://github.com/vasilik23/lingoflow/pull/593),
ветка `agent/ai-writing-candidate-4`, модель `openai/gpt-oss-120b`, `temperature=0.2`,
`reasoning_effort="medium"`, `max_completion_tokens=4000`, `strict: True`).
Production-промпт не менялся; `quality_accepted=false`.

## Что проверялось
Кандидат #4 объединял сработавший в кандидате #3 запрет на ложные правки с явным
общим правилом польского предложно-падежного управления (статика с местным падежом
после `w`, `na`, `o`, `przy` при стативных глаголах `być`, `uczestniczyć` vs движение
с винительным падежом).

## Результаты двух контрольных запросов (через штатный QA-путь и квоту)
- **`class-error/RU`:** HTTP 503 за 4463 мс (в безопасном runtime-логе:
  `writing_ai_feedback_rejected kind=conflicting_edits`). Защитный фильтр корректно
  заблокировал противоречивые пересекающиеся правки модели; текст ответа не выводился.
- **`class-correct/RU`:** HTTP 503 за 2053 мс (в безопасном runtime-логе:
  `writing_ai_provider_failed kind=http status=400`). Сбой провайдера без тела ответа —
  лингвистический результат отсутствует.
- Повторов и обхода квоты не было (за день израсходовано 4/10 окна QA: 2 на кандидата #3
  и 2 на кандидата #4).

## Решение и следующий шаг
По регламенту `lingoflow-ai-evaluation` кандидат #4 остановлен, draft
[PR #593](https://github.com/vasilik23/lingoflow/pull/593) закрыт без merge, ветвевой флаг
`GROQ_WRITING_ENABLED` переведён в `false`, ветвевой Preview пересобран.

**Инженерный вывод после 4 кандидатов на `openai/gpt-oss-120b (medium)`:**
микро-правки промпта на текущей связке `openai/gpt-oss-120b + reasoning_effort=medium + strict json_schema`
упёрлись в потолок надёжности модели (либо неверный падеж `na lekcję`, либо конфликтующие
правки / `HTTP 400` провайдера). Для кандидата #5 следует проверять **смену модели Groq
и/или `reasoning_effort="high"`** (сохраняя сработавший запрет на ложные правки из кандидата #3).
