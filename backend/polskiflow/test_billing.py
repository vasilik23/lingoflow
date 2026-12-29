import hashlib
import hmac
import json
import time
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.billing import verify_stripe_signature


def _sign(payload: bytes, secret: str, ts: int | None = None) -> str:
    timestamp = int(time.time()) if ts is None else ts
    sig = hmac.new(secret.encode("utf-8"), f"{timestamp}.".encode("utf-8") + payload, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={sig}"


class BillingTests(TestCase):
    def test_verify_stripe_signature_validates_hmac_and_timestamp(self):
        payload = b'{"id":"evt_1"}'
        secret = "whsec_test_123"
        self.assertTrue(verify_stripe_signature(payload, _sign(payload, secret), secret))
        self.assertFalse(verify_stripe_signature(payload, _sign(payload, "wrong"), secret))
        self.assertFalse(verify_stripe_signature(payload, _sign(payload, secret, ts=int(time.time()) - 900), secret))

    @override_settings(BILLING_ENABLED=False)
    def test_billing_routes_return_404_when_disabled(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "pro@example.test", "pl")
        self.client.cookies[ACCESS_COOKIE] = "tok"
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            self.assertEqual(self.client.post(reverse("billing-checkout")).status_code, 404)
        self.assertEqual(self.client.post(reverse("billing-webhook-stripe"), data=b"{}", content_type="application/json").status_code, 404)

    @override_settings(BILLING_ENABLED=True, PUBLIC_APP_ORIGIN="https://lingoflow-learn.vercel.app")
    def test_checkout_redirects_signed_in_user_to_stripe_session(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "pro@example.test", "pl")
        self.client.cookies[ACCESS_COOKIE] = "tok"
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.billing.create_stripe_checkout_session", return_value="https://checkout.stripe.com/c/pay/cs_test_1") as mock_session,
        ):
            res = self.client.post(reverse("billing-checkout"))
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], "https://checkout.stripe.com/c/pay/cs_test_1")
        mock_session.assert_called_once()

    @override_settings(BILLING_ENABLED=True, STRIPE_WEBHOOK_SECRET="whsec_test_123")
    def test_webhook_verifies_signature_and_updates_subscription(self):
        bad = self.client.post(reverse("billing-webhook-stripe"), data=b"{}", content_type="application/json")
        self.assertEqual(bad.status_code, 400)

        completed_payload = json.dumps({
            "type": "checkout.session.completed",
            "data": {"object": {
                "client_reference_id": "10000000-0000-4000-8000-000000000001",
                "customer": "cus_123",
                "subscription": "sub_123",
            }},
        }).encode("utf-8")
        with patch("polskiflow.billing.upsert_subscription") as mock_upsert:
            ok = self.client.post(
                reverse("billing-webhook-stripe"),
                data=completed_payload,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=_sign(completed_payload, "whsec_test_123"),
            )
        self.assertEqual(ok.status_code, 200)
        mock_upsert.assert_called_once_with(
            user_id="10000000-0000-4000-8000-000000000001",
            plan="pro",
            status="active",
            provider_customer_id="cus_123",
            provider_subscription_id="sub_123",
        )

    @override_settings(BILLING_ENABLED=True)
    def test_pricing_shows_checkout_button_for_signed_in_user_when_billing_enabled(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "pro@example.test", "pl")
        self.client.cookies[ACCESS_COOKIE] = "tok"
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.billing.has_pro_plan", return_value=False),
        ):
            res = self.client.get(reverse("pricing"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, reverse("billing-checkout"))

    @override_settings(BILLING_ENABLED=True)
    def test_pricing_shows_portal_button_for_active_pro_user(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "pro@example.test", "pl")
        self.client.cookies[ACCESS_COOKIE] = "tok"
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.billing.has_pro_plan", return_value=True),
        ):
            res = self.client.get(reverse("pricing") + "?checkout=success")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, reverse("billing-portal"))

    @override_settings(BILLING_ENABLED=True, PUBLIC_APP_ORIGIN="https://lingoflow-learn.vercel.app")
    def test_checkout_prevents_double_subscription_for_pro_user(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "pro@example.test", "pl")
        self.client.cookies[ACCESS_COOKIE] = "tok"
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.billing.has_pro_plan", return_value=True),
            patch("polskiflow.billing.create_stripe_checkout_session") as mock_session,
        ):
            res = self.client.post(reverse("billing-checkout"))
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], reverse("pricing"))
        mock_session.assert_not_called()

    @override_settings(BILLING_ENABLED=True, PUBLIC_APP_ORIGIN="https://lingoflow-learn.vercel.app")
    def test_billing_portal_redirects_when_customer_exists(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "pro@example.test", "pl")
        self.client.cookies[ACCESS_COOKIE] = "tok"
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.billing._load_customer_id", return_value="cus_123"),
            patch("polskiflow.billing.create_stripe_portal_session", return_value="https://billing.stripe.com/p/session_1"),
        ):
            res = self.client.post(reverse("billing-portal"))
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], "https://billing.stripe.com/p/session_1")

    @override_settings(BILLING_ENABLED=True, STRIPE_WEBHOOK_SECRET="whsec_test_123")
    def test_webhook_handles_lifecycle_events_and_errors(self):
        # Oversized payload -> 413
        big_payload = b"x" * (262144 + 10)
        res_big = self.client.post(
            reverse("billing-webhook-stripe"),
            data=big_payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=_sign(big_payload, "whsec_test_123"),
        )
        self.assertEqual(res_big.status_code, 413)

        # Unpaid checkout session is ignored
        unpaid = json.dumps({
            "type": "checkout.session.completed",
            "data": {"object": {
                "client_reference_id": "10000000-0000-4000-8000-000000000001",
                "payment_status": "unpaid",
                "customer": "cus_123",
                "subscription": "sub_123",
            }},
        }).encode("utf-8")
        with patch("polskiflow.billing.upsert_subscription") as mock_upsert:
            res_unpaid = self.client.post(
                reverse("billing-webhook-stripe"),
                data=unpaid,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=_sign(unpaid, "whsec_test_123"),
            )
        self.assertEqual(res_unpaid.status_code, 200)
        mock_upsert.assert_not_called()

        # Subscription updated & deleted & invoice events & refund
        for event_type, obj, expected_status in [
            ("customer.subscription.updated", {"id": "sub_1", "status": "active", "current_period_end": 1800000000}, "active"),
            ("customer.subscription.deleted", {"id": "sub_1", "status": "canceled"}, "canceled"),
            ("invoice.payment_failed", {"subscription": "sub_1"}, "past_due"),
            ("invoice.paid", {"subscription": "sub_1"}, "active"),
            ("charge.refunded", {"subscription": "sub_1"}, "canceled"),
        ]:
            payload = json.dumps({"type": event_type, "data": {"object": obj}}).encode("utf-8")
            with patch("polskiflow.billing._update_subscription_by_provider_id") as mock_upd:
                res = self.client.post(
                    reverse("billing-webhook-stripe"),
                    data=payload,
                    content_type="application/json",
                    HTTP_STRIPE_SIGNATURE=_sign(payload, "whsec_test_123"),
                )
            self.assertEqual(res.status_code, 200)
            mock_upd.assert_called_once()
            self.assertEqual(mock_upd.call_args.kwargs["status"], expected_status)

        # Supabase write failure returns 500 so Stripe retries
        sub_upd = json.dumps({
            "type": "customer.subscription.updated",
            "data": {"object": {"id": "sub_1", "status": "active"}},
        }).encode("utf-8")
        with patch("polskiflow.billing._update_subscription_by_provider_id", side_effect=RuntimeError("db down")):
            res_err = self.client.post(
                reverse("billing-webhook-stripe"),
                data=sub_upd,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=_sign(sub_upd, "whsec_test_123"),
            )
        self.assertEqual(res_err.status_code, 500)

    @override_settings(BILLING_ENABLED=True, AI_WRITING_ENABLED=True, AI_SPEAKING_ENABLED=True)
    def test_ai_endpoints_return_402_when_billing_enabled_and_not_pro(self):
        user = SupabaseUser("10000000-0000-4000-8000-000000000001", "free@example.test", "pl")
        self.client.cookies[ACCESS_COOKIE] = "tok"
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.billing.has_pro_plan", return_value=False),
        ):
            w_res = self.client.post("/writing/ai-review/", data=b"{}", content_type="application/json")
            s_res = self.client.post("/speaking/ai-review/", data=b"{}", content_type="application/json")
        self.assertEqual(w_res.status_code, 402)
        self.assertEqual(w_res.json()["upgrade_url"], "/pricing/")
        self.assertEqual(s_res.status_code, 402)
        self.assertEqual(s_res.json()["upgrade_url"], "/pricing/")

    def test_has_pro_plan_checks_active_and_trialing_only(self):
        from polskiflow.billing import has_pro_plan

        class _FakeResp:
            def __init__(self, rows):
                self._rows = rows

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(self._rows).encode("utf-8")

        with override_settings(
            BILLING_ENABLED=True,
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_ANON_KEY="anon",
            SUPABASE_SERVICE_ROLE_KEY="srv",
        ):
            with patch("polskiflow.billing.urlopen", return_value=_FakeResp([{"plan": "pro", "status": "active"}])):
                self.assertTrue(has_pro_plan("tok", "user-1"))
            with patch("polskiflow.billing.urlopen", return_value=_FakeResp([{"plan": "pro", "status": "past_due"}])):
                self.assertFalse(has_pro_plan("tok", "user-1"))
            with patch("polskiflow.billing.urlopen", side_effect=OSError("net")):
                self.assertFalse(has_pro_plan("tok", "user-1"))
