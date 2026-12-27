"""Stripe checkout, webhook verification, and Pro entitlement helpers."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from polskiflow.auth_views import require_browser_user


def billing_enabled() -> bool:
    return bool(getattr(settings, "BILLING_ENABLED", False))


def verify_stripe_signature(payload: bytes, sig_header: str, secret: str, *, tolerance: int = 300) -> bool:
    if not payload or not sig_header or not secret:
        return False
    parts: dict[str, list[str]] = {}
    for item in sig_header.split(","):
        key, _, val = item.strip().partition("=")
        if key and val:
            parts.setdefault(key, []).append(val)
    timestamps = parts.get("t", [])
    signatures = parts.get("v1", [])
    if not timestamps or not signatures:
        return False
    try:
        ts = int(timestamps[0])
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > tolerance:
        return False
    signed = f"{ts}.".encode("utf-8") + payload
    expected = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return any(constant_time_compare(expected, candidate) for candidate in signatures)


def create_stripe_checkout_session(
    *,
    user_id: str,
    email: str,
    success_url: str,
    cancel_url: str,
) -> str:
    secret_key = getattr(settings, "STRIPE_SECRET_KEY", "").strip()
    price_id = getattr(settings, "STRIPE_PRICE_ID_PRO", "").strip()
    if not secret_key or not price_id:
        raise RuntimeError("Stripe billing is not configured")
    body = urlencode({
        "mode": "subscription",
        "line_items[0][price]": price_id,
        "line_items[0][quantity]": "1",
        "client_reference_id": user_id,
        "customer_email": email,
        "success_url": success_url,
        "cancel_url": cancel_url,
        "metadata[user_id]": user_id,
        "subscription_data[metadata][user_id]": user_id,
    }).encode("utf-8")
    req = Request(
        "https://api.stripe.com/v1/checkout/sessions",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {secret_key}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    url = data.get("url")
    if not url:
        raise RuntimeError("Stripe session response missing url")
    return url


def upsert_subscription(
    *,
    user_id: str,
    plan: str,
    status: str,
    provider_customer_id: str = "",
    provider_subscription_id: str = "",
    current_period_end: str | None = None,
) -> None:
    supabase_url = getattr(settings, "SUPABASE_URL", "").strip().rstrip("/")
    service_key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not supabase_url or not service_key or not user_id:
        return
    payload = {
        "user_id": user_id,
        "plan": plan,
        "status": status,
        "provider": "stripe",
        "provider_customer_id": provider_customer_id or None,
        "provider_subscription_id": provider_subscription_id or None,
        "current_period_end": current_period_end,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    req = Request(
        f"{supabase_url}/rest/v1/user_subscriptions?on_conflict=user_id",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates",
        },
    )
    with urlopen(req, timeout=10):
        return


def _update_subscription_by_provider_id(
    *,
    provider_subscription_id: str,
    plan: str,
    status: str,
    current_period_end: str | None = None,
) -> None:
    supabase_url = getattr(settings, "SUPABASE_URL", "").strip().rstrip("/")
    service_key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not supabase_url or not service_key or not provider_subscription_id:
        return
    payload = {
        "plan": plan,
        "status": status,
        "current_period_end": current_period_end,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    query = urlencode({"provider_subscription_id": f"eq.{provider_subscription_id}"})
    req = Request(
        f"{supabase_url}/rest/v1/user_subscriptions?{query}",
        data=json.dumps(payload).encode("utf-8"),
        method="PATCH",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
        },
    )
    with urlopen(req, timeout=10):
        return


def has_pro_plan(access_token: str | None, user_id: str | None) -> bool:
    supabase_url = getattr(settings, "SUPABASE_URL", "").strip().rstrip("/")
    anon_key = getattr(settings, "SUPABASE_ANON_KEY", "").strip()
    if not billing_enabled() or not supabase_url or not anon_key or not access_token or not user_id:
        return False
    req = Request(
        f"{supabase_url}/rest/v1/user_subscriptions?select=plan,status&user_id=eq.{user_id}&limit=1",
        headers={
            "apikey": anon_key,
            "Authorization": f"Bearer {access_token}",
        },
    )
    try:
        with urlopen(req, timeout=5) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError, HTTPError, URLError):
        return False
    if not rows:
        return False
    row = rows[0]
    return row.get("plan") == "pro" and row.get("status") in {"active", "trialing"}


def request_has_pro_plan(request) -> bool:
    """Return cached per-request Pro entitlement for the authenticated browser user."""
    cached = getattr(request, "_is_pro_plan", None)
    if cached is not None:
        return cached
    user = getattr(request, "supabase_user", None)
    token = getattr(request, "supabase_access_token", None)
    result = has_pro_plan(token, str(user.id)) if billing_enabled() and user else False
    request._is_pro_plan = result
    return result


def _load_customer_id(access_token: str | None, user_id: str | None) -> str:
    supabase_url = getattr(settings, "SUPABASE_URL", "").strip().rstrip("/")
    anon_key = getattr(settings, "SUPABASE_ANON_KEY", "").strip()
    if not billing_enabled() or not supabase_url or not anon_key or not access_token or not user_id:
        return ""
    req = Request(
        f"{supabase_url}/rest/v1/user_subscriptions?select=provider_customer_id&user_id=eq.{user_id}&limit=1",
        headers={
            "apikey": anon_key,
            "Authorization": f"Bearer {access_token}",
        },
    )
    try:
        with urlopen(req, timeout=5) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError, HTTPError, URLError):
        return ""
    if not rows:
        return ""
    return str(rows[0].get("provider_customer_id") or "").strip()


def create_stripe_portal_session(*, customer_id: str, return_url: str) -> str:
    secret_key = getattr(settings, "STRIPE_SECRET_KEY", "").strip()
    if not secret_key or not customer_id:
        raise RuntimeError("Stripe Billing Portal is not configured.")
    body = urlencode({
        "customer": customer_id,
        "return_url": return_url,
    }).encode("utf-8")
    req = Request(
        "https://api.stripe.com/v1/billing_portal/sessions",
        data=body,
        headers={
            "Authorization": f"Bearer {secret_key}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    url = data.get("url")
    if not url:
        raise RuntimeError("Stripe did not return a billing portal URL.")
    return url


@require_browser_user
@require_POST
def billing_portal_view(request):
    if not billing_enabled():
        raise Http404
    customer_id = _load_customer_id(request.supabase_access_token, str(request.supabase_user.id))
    if not customer_id:
        return redirect("pricing")
    origin = settings.PUBLIC_APP_ORIGIN.rstrip("/")
    try:
        url = create_stripe_portal_session(
            customer_id=customer_id,
            return_url=f"{origin}{reverse('pricing')}",
        )
    except (OSError, ValueError, RuntimeError, HTTPError, URLError):
        return HttpResponse(status=503)
    return redirect(url)


@require_browser_user
@require_POST
def billing_checkout_view(request):
    if not billing_enabled():
        raise Http404
    origin = settings.PUBLIC_APP_ORIGIN.rstrip("/")
    success_url = f"{origin}{reverse('pricing')}?checkout=success"
    cancel_url = f"{origin}{reverse('pricing')}?checkout=cancel"
    try:
        url = create_stripe_checkout_session(
            user_id=str(request.supabase_user.id),
            email=request.supabase_user.email or "",
            success_url=success_url,
            cancel_url=cancel_url,
        )
    except (OSError, ValueError, RuntimeError, HTTPError, URLError):
        return HttpResponse(status=503)
    return redirect(url)


@csrf_exempt
@require_POST
def billing_webhook_view(request):
    if not billing_enabled():
        raise Http404
    secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "").strip()
    sig = request.headers.get("Stripe-Signature", "")
    if not verify_stripe_signature(request.body, sig, secret):
        return HttpResponse(status=400)
    try:
        event = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return HttpResponse(status=400)

    event_type = event.get("type", "")
    obj = (event.get("data") or {}).get("object") or {}
    metadata = obj.get("metadata") or {}
    user_id = str(metadata.get("user_id") or obj.get("client_reference_id") or "").strip()

    if event_type == "checkout.session.completed" and user_id:
        upsert_subscription(
            user_id=user_id,
            plan="pro",
            status="active",
            provider_customer_id=str(obj.get("customer") or ""),
            provider_subscription_id=str(obj.get("subscription") or ""),
        )
    elif event_type in {"customer.subscription.updated", "customer.subscription.deleted"}:
        sub_status = str(obj.get("status") or "canceled")
        is_pro = event_type != "customer.subscription.deleted" and sub_status in {"active", "trialing"}
        period_end = obj.get("current_period_end")
        iso_end = datetime.fromtimestamp(period_end, tz=timezone.utc).isoformat() if isinstance(period_end, (int, float)) else None
        sub_id = str(obj.get("id") or "").strip()
        if user_id:
            upsert_subscription(
                user_id=user_id,
                plan="pro" if is_pro else "free",
                status="canceled" if event_type == "customer.subscription.deleted" else sub_status,
                provider_customer_id=str(obj.get("customer") or ""),
                provider_subscription_id=sub_id,
                current_period_end=iso_end,
            )
        elif sub_id:
            _update_subscription_by_provider_id(
                provider_subscription_id=sub_id,
                plan="pro" if is_pro else "free",
                status="canceled" if event_type == "customer.subscription.deleted" else sub_status,
                current_period_end=iso_end,
            )
    elif event_type == "invoice.payment_failed":
        sub_id = str(obj.get("subscription") or "").strip()
        if sub_id:
            _update_subscription_by_provider_id(
                provider_subscription_id=sub_id,
                plan="pro",
                status="past_due",
            )
    return JsonResponse({"ok": True})
