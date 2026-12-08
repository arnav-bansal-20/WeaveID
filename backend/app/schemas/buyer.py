"""Buyer profile and requirement management schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BuyerRequirementCreateRequest(BaseModel):
    product_category: str = Field(min_length=2, max_length=120)
    textile_style: str = Field(default="any", max_length=120)
    fabric_preference: str = Field(default="any", max_length=80)
    budget_min_paise: int = Field(gt=0)
    budget_max_paise: int = Field(gt=0)
    quantity_min: int = Field(default=1, ge=1)
    quantity_max: int = Field(default=1, ge=1)
    manufacturing_preference: str = Field(default="any", max_length=64)
    authentication_required: bool = False


class BuyerRequirementUpdateRequest(BaseModel):
    product_category: str | None = Field(default=None, min_length=2, max_length=120)
    textile_style: str | None = Field(default=None, max_length=120)
    fabric_preference: str | None = Field(default=None, max_length=80)
    budget_min_paise: int | None = Field(default=None, gt=0)
    budget_max_paise: int | None = Field(default=None, gt=0)
    quantity_min: int | None = Field(default=None, ge=1)
    quantity_max: int | None = Field(default=None, ge=1)
    manufacturing_preference: str | None = Field(default=None, max_length=64)
    authentication_required: bool | None = None
    is_active: bool | None = None


class BuyerProfileUpdateRequest(BaseModel):
    business_or_buyer_name: str | None = Field(default=None, min_length=2, max_length=150)
    buyer_type: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=32)


class BuyerRequirementResponse(BaseModel):
    id: int
    product_category: str
    textile_style: str
    fabric_preference: str
    budget_min_paise: int
    budget_max_paise: int
    quantity_min: int
    quantity_max: int
    manufacturing_preference: str
    authentication_required: bool
    is_active: bool
    is_simulated: bool


class BuyerProfileResponse(BaseModel):
    """Public/artisan-safe buyer summary (never exposes private contact details)."""

    id: int
    external_buyer_code: str | None
    business_or_buyer_name: str
    buyer_type: str
    city: str
    state: str
    is_simulated: bool
    status: str
    requirements: list[BuyerRequirementResponse]


class BuyerPrivateProfileResponse(BuyerProfileResponse):
    """Authenticated buyer's own profile including private contact details."""

    contact_email: str | None
    contact_phone: str | None
