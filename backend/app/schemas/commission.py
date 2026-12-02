from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMResponse, StrictRequest


class CommissionCreateRequest(StrictRequest):
    listing_id: uuid.UUID
    notes: str = Field(default="", max_length=1000)


class AttachFingerprintRequest(StrictRequest):
    fingerprint_id: uuid.UUID


class SubmitProgressRequest(StrictRequest):
    progress_image_id: uuid.UUID


class VerifyDeliveryRequest(StrictRequest):
    delivery_image_id: uuid.UUID


class CancelCommissionRequest(StrictRequest):
    reason: str = Field(min_length=3, max_length=500)


class OpenDisputeRequest(StrictRequest):
    reason: str = Field(min_length=5, max_length=2000)


class CommissionOut(ORMResponse):
    id: uuid.UUID
    listing_id: uuid.UUID
    negotiation_id: uuid.UUID | None
    buyer_id: uuid.UUID
    weaver_id: uuid.UUID
    fingerprint_id: uuid.UUID | None
    progress_image_id: uuid.UUID | None
    delivery_verification_id: uuid.UUID | None
    notes: str
    total_paise: int
    yarn_tranche_paise: int
    final_tranche_paise: int
    funded_paise: int
    released_paise: int
    refunded_paise: int
    state: str
    version: int
    created_at: datetime
    updated_at: datetime
