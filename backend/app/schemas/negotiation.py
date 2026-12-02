from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMResponse, StrictRequest


class NegotiationStartRequest(StrictRequest):
    listing_id: uuid.UUID
    offer_paise: int = Field(gt=0, le=100_000_000_00)
    message: str = Field(default="", max_length=500)


class CounterOfferRequest(StrictRequest):
    amount_paise: int = Field(gt=0, le=100_000_000_00)
    message: str = Field(default="", max_length=500)


class OfferOut(ORMResponse):
    id: uuid.UUID
    by_user_id: uuid.UUID
    amount_paise: int
    message: str
    created_at: datetime


class NegotiationOut(ORMResponse):
    id: uuid.UUID
    listing_id: uuid.UUID
    buyer_id: uuid.UUID
    weaver_id: uuid.UUID
    status: str
    agreed_price_paise: int | None
    offers: list[OfferOut]
    created_at: datetime
    updated_at: datetime
