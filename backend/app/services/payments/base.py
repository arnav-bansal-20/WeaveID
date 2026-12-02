"""Abstract payment/escrow provider interface. Swap MockPaymentProvider for Razorpay X / Route later."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ProviderReceipt:
    provider: str
    provider_ref: str
    status: Literal["pending", "succeeded", "failed"]


@dataclass(frozen=True)
class VerifiedWebhookEvent:
    provider: str
    event_id: str
    event_type: Literal["payment.captured", "payment.failed"]
    commission_id: uuid.UUID
    provider_ref: str
    amount_paise: int


class PaymentProvider(ABC):
    name: str

    @abstractmethod
    def collect_escrow_funds(self, *, commission_id: uuid.UUID, amount_paise: int) -> ProviderReceipt: ...

    @abstractmethod
    def release_payout(
        self, *, commission_id: uuid.UUID, weaver_id: uuid.UUID, amount_paise: int
    ) -> ProviderReceipt: ...

    @abstractmethod
    def refund_escrow(self, *, commission_id: uuid.UUID, buyer_id: uuid.UUID, amount_paise: int) -> ProviderReceipt: ...

    @abstractmethod
    def verify_webhook(self, raw_body: bytes, signature_header: str | None) -> VerifiedWebhookEvent: ...
