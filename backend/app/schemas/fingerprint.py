from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMResponse, StrictRequest


class FingerprintRegisterRequest(StrictRequest):
    image_id: uuid.UUID
    listing_id: uuid.UUID | None = None
    patch_note: str = Field(default="", max_length=200)


class FingerprintOut(ORMResponse):
    id: uuid.UUID
    weaver_id: uuid.UUID
    listing_id: uuid.UUID | None
    image_id: uuid.UUID
    patch_note: str
    model_version: str
    classifier_label: str
    classifier_score: float
    status: str
    created_at: datetime


class FingerprintVerifyRequest(StrictRequest):
    probe_image_id: uuid.UUID


class FingerprintVerificationOut(ORMResponse):
    id: uuid.UUID
    fingerprint_id: uuid.UUID
    requested_by: uuid.UUID
    image_id: uuid.UUID
    commission_id: uuid.UUID | None
    similarity: float
    threshold: float
    passed: bool
    created_at: datetime
