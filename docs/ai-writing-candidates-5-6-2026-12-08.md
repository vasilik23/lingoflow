# ИИ-письмо · пятый и шестой кандидаты 8 декабря 2026 (`AILIVE-27-03`)

Оба кандидата проверялись строго в изолированных защищённых Vercel Preview через
штатный QA-путь авторизованного пользователя с явным согласием и квотой (без
повторов, без обхода квоты и без прямых вызовов провайдера). Production-промпт
и Production-модель не менялись; `quality_accepted=false`.

## Кандидат #5 (`openai/gpt-oss-120b`, `reasoning_effort="high"`)
- **Артефакт:** commit `b910b26260f68d47cb40db5af27cdb2accff040d`, draft
  [PR #596](https://github.com/vasilik23/lingoflow/pull/596), ветка
  `agent/ai-writing-candidate-5`.
- **Гипотеза:** повышение `reasoning_effort` с `"medium"` до `"high"` и
  `max_completion_tokens` до `6000` поверх запрета на ложные правки из кандидата #3
  и краткого правила польского предложно-падежного управления (статика → местный
  падеж, движение → винительный падеж).
- **Результаты двух контрольных запросов (`node ops/writing-quality.mjs`):**
  - **`class-correct/RU`:** HTTP 200 (3917 мс), `checks_passed: true`, `0` ошибок,
    `grammar: 5/5`, `0` ложных правок.
  - **`class-error/RU`:** HTTP 200 (6331 мс), `checks_passed: false` —
    `required_edit_not_demonstrated` (`class-locative`) и `forbidden_edit`
    (`class-locative`). Ложных правок не было (`Proszę przesłać materiały.` не
    затронута), но модель вновь выдала форму винительного падежа (`na lekcję`)
    вместо местного (`na lekcji`).
- **Решение:** кандидат #5 остановлен после 2 запросов, draft
  [PR #596](https://github.com/vasilik23/lingoflow/pull/596) закрыт без merge,
  ветвевой флаг `GROQ_WRITING_ENABLED` переведён в `false`, Preview пересобран.

## Кандидат #6 (`llama-3.3-70b-versatile`, `json_object` без `reasoning_effort`)
- **Артефакт:** commit `5f569b9ccd1f54c36fda3861d55bc62e36255c22`, draft
  [PR #597](https://github.com/vasilik23/lingoflow/pull/597), ветка
  `agent/ai-writing-candidate-6`.
- **Гипотеза:** переключение на альтернативную production-модель Groq
  (`llama-3.3-70b-versatile`, `response_format={"type": "json_object"}`, без
  `reasoning_effort`) при сохранении серверной валидации схемы и запрета на ложные
  правки.
- **Результаты двух контрольных запросов:**
  - **`class-error/RU`:** HTTP 503 (773 мс; в безопасном runtime-логе:
    `writing_ai_provider_failed kind=http status=404`).
  - **`class-correct/RU`:** HTTP 503 (303 мс; в безопасном runtime-логе:
    `writing_ai_provider_failed kind=http status=404`).
- **Решение:** кандидат #6 остановлен, draft
  [PR #597](https://github.com/vasilik23/lingoflow/pull/597) закрыт без merge,
  ветвевой флаг `GROQ_WRITING_ENABLED` переведён в `false`, Preview пересобран.

## Статус квоты и инженерный вывод
- За текущее скользящее 24-часовое окно QA израсходовано **8/10** попыток
  (по 2 на кандидаты #3, #4, #5, #6); осталось **2/10** попыток — сохранены, чтобы
  не расходовать их вслепую до проверки доступных моделей.
- **Главный вывод по `AILIVE-27-03`:**
  1. Для `openai/gpt-oss-120b` даже `reasoning_effort="high"` + явное общее правило
     статики/движения стабильно воспроизводит `forbidden_edit` (`na lekcja → na lekcję`).
     Дальнейшие микро-правки промпта для `openai/gpt-oss-120b` исчерпаны.
  2. Попытка переключиться на `llama-3.3-70b-versatile` вернула `HTTP 404` от Groq
     в текущем аккаунте (а `meta-llama/llama-4-*` и `kimi-k2` выведены из эксплуатации
     на платформе Groq).
  3. **Следующий шаг требует решения владельца по модели/провайдеру:**
     - либо проверить в Groq Console, какие активные модели (кроме `openai/gpt-oss-120b`)
       доступны в текущем аккаунте,
     - либо подключить OpenAI-совместимый endpoint более сильной многоязычной модели
       (например, OpenAI `gpt-4.1-mini` / `gpt-5-mini` или Gemini OpenAI-compat endpoint —
       транспорт `review_text()` уже использует стандартный `/chat/completions`).
