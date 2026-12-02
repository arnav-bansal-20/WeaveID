"""Mock payment provider. Zero real money moves; every call returns a deterministic receipt.

Webhook signatures use a timestamped HMAC-SHA256 scheme identical in spirit to Stripe / Razorpay:
    X-WeaveID-Signature: t=<unix_seconds>,v1=<hex_hmac_sha256(secret, "{t}.{raw_body}")>
Verification enforces both constant-time digest comparison and a bounded timestamp window.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from functools import lru_cache

from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.core.errors import Unauthorized, Unprocessable
from app.services.payments.base import PaymentProvider, ProviderReceipt, VerifiedWebhookEvent


class _MockWebhookBody(BaseModel):
    event_id: str = Field(min_length=4, max_length=120)
    event_type: str
    commission_id: uuid.UUID
    provider_ref: str = Field(min_length=4, max_length=120)
    amount_paise: int = Field(gt=0)


def sign_mock_webhook(raw_body: bytes, secret: str, *, timestamp: int | None = None) -> str:
    ts = int(time.time()) if timestamp is None else timestamp
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + raw_body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def _parse_sig_header(header: str) -> tuple[int, str]:
    parts: dict[str, str] = {}
    for item in header.split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            parts[k.strip()] = v.strip()
    if "t" not in parts or "v1" not in parts:
        raise Unauthorized("malformed webhook signature header")
    try:
        return int(parts["t"]), parts["v1"]
    except ValueError:
        raise Unauthorized("malformed webhook timestamp") from None


class MockPaymentProvider(PaymentProvider):
    name = "mock"

    def collect_escrow_funds(self, *, commission_id: uuid.UUID, amount_paise: int) -> ProviderReceipt:
        status = "succeeded" if get_settings().mock_payment_auto_capture else "pending"
        return ProviderReceipt(provider=self.name, provider_ref=f"mock_fund_{uuid.uuid4().hex}", status=status)

    def release_payout(self, *, commission_id: uuid.UUID, weaver_id: uuid.UUID, amount_paise: int) -> ProviderReceipt:
        return ProviderReceipt(provider=self.name, provider_ref=f"mock_rel_{uuid.uuid4().hex}", status="succeeded")

    def refund_escrow(self, *, commission_id: uuid.UUID, buyer_id: uuid.UUID, amount_paise: int) -> ProviderReceipt:
        return ProviderReceipt(provider=self.name, provider_ref=f"mock_ref_{uuid.uuid4().hex}", status="succeeded")

    def verify_webhook(self, raw_body: bytes, signature_header: str | None) -> VerifiedWebhookEvent:
        if not signature_header:
            raise Unauthorized("missing webhook signature")
        s = get_settings()
        ts, given_sig = _parse_sig_header(signature_header)
        now = int(time.time())
        if abs(now - ts) > s.payment_webhook_tolerance_seconds:
            raise Unauthorized("webhook signature timestamp outside tolerance window")

        expected = hmac.new(
            s.payment_webhook_secret.get_secret_value().encode(),
            f"{ts}.".encode() + raw_body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, given_sig):
            raise Unauthorized("invalid webhook signature")

        try:
            parsed = _MockWebhookBody.model_validate(json.loads(raw_body.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError, ValidationError):
            raise Unprocessable("invalid webhook payload") from None

        if parsed.event_type not in ("payment.captured", "payment.failed"):
            raise Unprocessable("unsupported webhook event_type")

        return VerifiedWebhookEvent(
            provider=self.name,
            event_id=parsed.event_id,
            event_type=parsed.event_type,  # type: ignore[arg-type]
            commission_id=parsed.commission_id,
            provider_ref=parsed.provider_ref,
            amount_paise=parsed.amount_paise,
        )


@lru_cache
def get_payment_provider() -> PaymentProvider:
    return MockPaymentProvider()
