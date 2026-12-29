---
name: lingoflow-billing-analytics
description: Implement and audit LingoFlow monetization (Stripe/MoR), Pro entitlement gating, EU compliance/GDPR, funnel analytics, UTM attribution, and AI unit economics.
---

# LingoFlow Billing, GDPR & Analytics

## Monetization & Stripe / MoR invariants (never enable `BILLING_ENABLED=true` until all hold)
1. **Real Free vs Pro boundary:** every paid feature (e.g., expanded AI writing/speaking quotas, Pro-only drills/exams) must enforce `request_has_pro_plan(request)` server-side. Never charge for Pro when Free users get identical access.
2. **Self-service cancellation & lifecycle:**
   - Expose `POST {% url 'billing-portal' %}` in `pricing.html` (when `is_pro`) and `profile.html`.
   - Handle `?checkout=success` and `?checkout=cancel` cleanly on `/pricing/`.
   - **Account deletion (`account_views.py` / `delete-account`):** always cancel any active Stripe subscription before deleting `auth.users` (or block deletion with a direct Billing Portal link) so deleted users are never billed again.
3. **Webhook reliability (`backend/polskiflow/billing.py`):**
   - Use `supabase_urlopen` (Keep-Alive + `certifi`) and `urlencode` for query parameters; enforce a body size limit before signature verification.
   - Return `500` (never `200 {"ok": True}`) if `SUPABASE_SERVICE_ROLE_KEY` is missing or Supabase write fails so Stripe retries.
   - Verify `payment_status == "paid"` on `checkout.session.completed`, preserve `current_period_end` on `invoice.payment_failed`, handle `invoice.paid`, `charge.refunded`, and `charge.dispute.created`, and prevent duplicate checkout sessions for active Pro users.
4. **EU legal & GDPR compliance:**
   - Collect explicit EU 14-day withdrawal waiver (`consent_collection[terms_of_service]`) and handle VAT (Stripe Tax or Merchant of Record such as Paddle / Lemon Squeezy).
   - Keep `backend/templates/privacy.html` and `privacy_export_store.py` 100% synchronized with real subprocessors (Supabase, Vercel/VPS, Groq, Cloudflare R2, Stripe, Sentry), cookies (`lingoflow_utm`), AI consent flow, and exported tables (`user_subscriptions`, `user_course_preferences`).
   - Localize price strings cleanly (never hardcode Cyrillic `"€7 / мес"` in EN/PL locales) and link `/pricing/` and `/terms/` from user navigation and registration.

## Funnel analytics, UTM, and AI unit economics
- **4-course funnel coverage (`learning_funnel.py`, `ops/first-week-learning-milestones.sql`):** validate lesson IDs for all 4 courses (`pl`, `es`, `en`, `it-pilot`), never fall back to Polish ORM `task()` for `en`.
- **End-to-end attribution:** connect `lingoflow_utm` (`utm.py`) with guest demo → registration → D0 lesson → D1/D7 retention → `/pricing/` → Pro conversion, with cohort denominators for `day_two_open` and user-level deduplication.
- **AI cost protection:** enforce tiered Free/Pro AI quotas, a global daily spend/call circuit breaker for Groq, and do not burn a user's quota on provider 5xx or rejected output.
