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
