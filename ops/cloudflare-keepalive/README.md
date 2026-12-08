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
