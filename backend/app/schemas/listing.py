from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field, model_validator

from app.schemas.common import ORMResponse, StrictRequest


class ListingCreate(StrictRequest):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    material: str = Field(min_length=2, max_length=80)
    weave_type: str = Field(default="", max_length=80)
    price_paise: int = Field(gt=0, le=100_000_000_00)  # <= ₹1 crore
    price_floor_paise: int = Field(gt=0, le=100_000_000_00)
    max_discount_bps: int = Field(default=1500, ge=0, le=5000)
    lead_time_days: int = Field(default=21, ge=1, le=365)
    image_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _floor_le_price(self) -> ListingCreate:
        if self.price_floor_paise > self.price_paise:
            raise ValueError("price_floor_paise must be <= price_paise")
        return self


class ListingUpdate(StrictRequest):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    material: str | None = Field(default=None, min_length=2, max_length=80)
    weave_type: str | None = Field(default=None, max_length=80)
    price_paise: int | None = Field(default=None, gt=0, le=100_000_000_00)
    price_floor_paise: int | None = Field(default=None, gt=0, le=100_000_000_00)
    max_discount_bps: int | None = Field(default=None, ge=0, le=5000)
    lead_time_days: int | None = Field(default=None, ge=1, le=365)


class ListingPublicOut(ORMResponse):
    """Public / buyer view — omits the weaver's private floor & max discount."""

    id: uuid.UUID
    weaver_id: uuid.UUID
    title: str
    description: str
    material: str
    weave_type: str
    price_paise: int
    lead_time_days: int
    status: str
    published_at: datetime | None
    image_ids: list[uuid.UUID]


class ListingOwnerOut(ListingPublicOut):
    price_floor_paise: int
    max_discount_bps: int
    approved_at: datetime | None
    version: int
    created_at: datetime
    updated_at: datetime
