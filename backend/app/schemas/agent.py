from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import ORMResponse, StrictRequest


class ProposeListingRequest(StrictRequest):
    craft_notes: str = Field(min_length=3, max_length=1000)
    material: str = Field(min_length=2, max_length=80)
    weave_type: str = Field(default="", max_length=80)
    lead_time_days: int = Field(default=21, ge=1, le=365)


class ProposePriceRequest(StrictRequest):
    listing_id: uuid.UUID


class ProposeOutreachRequest(StrictRequest):
    listing_id: uuid.UUID
    buyer_segment: str = Field(min_length=2, max_length=120)


class ProposeCounterRequest(StrictRequest):
    negotiation_id: uuid.UUID


class AgentDecisionRequest(StrictRequest):
    approve: bool


class AgentActionOut(ORMResponse):
    id: uuid.UUID
    weaver_id: uuid.UUID
    kind: str
    payload: dict[str, Any]
    rationale: str
    status: str
    result: dict[str, Any] | None
    decided_at: datetime | None
    created_at: datetime
