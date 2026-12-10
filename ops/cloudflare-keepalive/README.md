# Cloudflare Worker Cron Keepalive & R2 Audio CDN ($0/мес)

Две независимые оптимизации без платных тарифов, готовые к включению в любой момент:

## 1. Убрать холодный старт Vercel (Cloudflare Worker Cron keepalive)
Cloudflare Workers Free Tier включает до 100 000 запросов/день и Cron Triggers ($0/мес).
Каждые 5 минут Worker делает лёгкий `GET /health/` (~288 запросов/сутки, без кук и БД):

```bash
cd ops/cloudflare-keepalive
cp wrangler.toml.example wrangler.toml
# При подключении своего домена обновите KEEPALIVE_URL в wrangler.toml
npx wrangler login
npx wrangler deploy
```

## 2. Вынести аудио (43+ МБ) в Cloudflare R2 CDN (`AUDIO_BASE_URL`)
Cloudflare R2 Free Tier включает 10 ГБ хранения и $0 за исходящий трафик (egress).

1. Создайте публичный бакет R2 (например, `lingoflow-audio`) и привяжите кастомный домен (например, `https://audio.example.com`) с кешированием `Cache-Control: public, max-age=31536000, immutable`.
2. Синхронизируйте папку статики аудио в бакет, сохраняя префикс `polskiflow/audio/`:

```bash
rclone sync \
  backend/polskiflow/learning/static/polskiflow/audio \
  r2:lingoflow-audio/polskiflow/audio \
  --header-upload "Cache-Control: public, max-age=31536000, immutable"
```

3. Добавьте переменную окружения `AUDIO_BASE_URL=https://audio.example.com` в Vercel (Preview → проверка → Production).
   Пока `AUDIO_BASE_URL` пустая, Django автоматически отдаёт все записи локально через `/static/polskiflow/audio/...`.

## 3. CORS для офлайн-аудио PWA

Service worker загружает публичный MP3 целиком, чтобы затем отдавать плееру нужные диапазоны байтов без сети. В настройках CORS бакета `lingoflow-audio` добавьте production origin приложения и методы `GET` и `HEAD`. Для проверки на Preview добавьте его точный origin в тот же список.

```json
[
  {
    "AllowedOrigins": ["https://lingoflow-learn.vercel.app"],
    "AllowedMethods": ["GET", "HEAD"]
  }
]
```

После изменения проверьте реальный URL MP3 из урока командой `curl -sSI -H 'Origin: https://lingoflow-learn.vercel.app' "$AUDIO_URL"`. Ответ должен содержать `Content-Type: audio/mpeg` и `Access-Control-Allow-Origin: https://lingoflow-learn.vercel.app`. Если кастомный домен всё ещё отдаёт кешированный ответ без CORS, очистите кеш этих объектов и повторите проверку. Затем откройте «Сегодня» онлайн, перейдите в предложенный урок и отключите сеть перед запуском записи. [Документация Cloudflare R2](https://developers.cloudflare.com/r2/buckets/cors/)
