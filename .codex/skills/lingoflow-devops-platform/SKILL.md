---
name: lingoflow-devops-platform
description: Manage LingoFlow CI/CD, Vercel operations, Supabase migrations/backups, R2 audio CDN, and migration readiness to VPS/Docker/PaaS.
---

# LingoFlow DevOps & Platform Engineering

## Production & VPS/Docker migration checklist
LingoFlow runs stateless Django/HTMX (`backend/`) backed by Supabase (PostgreSQL + Auth + RLS) and Cloudflare R2 (`AUDIO_BASE_URL`). Before moving off Vercel Hobby to VPS/Docker/PaaS:
1. **Dependencies (`backend/pyproject.toml` + `requirements.lock`):** include `gunicorn`, `whitenoise`, and `redis` (`redis-py`). Never enable `REDIS_URL` in production without `redis` installed.
2. **WSGI & static files (`settings.py`):**
   - Place `WhiteNoiseMiddleware` **immediately after** `SecurityMiddleware`.
   - Configure `STORAGES["staticfiles"]` with `CompressedManifestStaticFilesStorage` outside Vercel so hashed assets support `immutable` caching safely.
   - Do not cache unhashed static filenames as `immutable` for 1 year.
3. **Health & readiness probes (`settings.py`, `operational_views.py`):**
   - Set `SECURE_REDIRECT_EXEMPT = [r"^health/$", r"^ready/$"]` so internal HTTP probes (Docker `HEALTHCHECK`, Nginx/Caddy, LB) return `200` instead of `301`.
   - In hosted production, `/ready/` must fail closed (`503`) if `DATABASE_URL` falls back to SQLite or if configured `REDIS_URL` is unreachable.
4. **Redis & multi-worker safety:**
   - Distributed `REDIS_URL` is required for `auth_cache.revoke_token`, `auth_rate_limit`, and `api_rate_limit` across Gunicorn workers or serverless instances.
   - Trust only verified proxy IP headers (`x-real-ip` / `x-vercel-forwarded-for` / right-most trusted hop), never spoofable left-most `X-Forwarded-For`.
5. **Release ID & observability:**
   - Support `APP_RELEASE` across `settings.py`, `pwa_version.py`, and `monitoring.py` (`Sentry`), and set `SENTRY_ENVIRONMENT` from `DJANGO_ENV` rather than `VERCEL` alone.
   - Keep `backend/.env.example` and `backend/README.md` synchronized with all active environment variables.

## Media, backups, and CI/CD hygiene
- **Audio CDN (Cloudflare R2):** when `AUDIO_BASE_URL` serves audio from R2, exclude `backend/polskiflow/learning/static/polskiflow/audio/` (~96 MB) via `.vercelignore` and `.dockerignore`. Periodically verify `HEAD` + CORS (`Access-Control-Allow-Origin`) for PWA offline audio caching.
- **Database migrations & backups:**
  - Every new table in `supabase/migrations/` must revoke `public, anon, authenticated`, enable RLS, and emit `notify pgrst, 'reload schema';`.
  - Run all `supabase/tests/*.sql` in CI against PostgreSQL 17.
  - Automate daily encrypted `pg_dump` backups to external storage (e.g., R2 with 30-day retention) and test restore drills; add external uptime alerting (1–5 min interval) on `/health/` and `/ready/`.
- **CI workflows (`.github/workflows/`):**
  - Pin runner versions (`ubuntu-24.04`), set `timeout-minutes` and `persist-credentials: false`, pin `actions/setup-node`, and run `manage.py test --parallel`, `manage.py check --deploy`, `ruff`, `pip-audit`, and all `test_*.cjs`.
