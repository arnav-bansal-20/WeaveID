"""Product and inventory schemas with strict private pricing separation."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class ProductCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    clothing_category: str = Field(min_length=2, max_length=80)
    fabric_material: str = Field(min_length=2, max_length=80)
    textile_style: str = Field(default="unknown", max_length=100)
    region: str = Field(default="unknown", max_length=120)
    colour: str = Field(default="", max_length=64)
    description: str = Field(default="", max_length=3000)
    catalogue_reference_id: str | None = Field(default=None, max_length=16)

    manufacturing_claim: str = Field(default="unknown", max_length=64)
    production_cost_paise: int = Field(ge=0)
    asking_price_paise: int = Field(gt=0)
    minimum_acceptable_price_paise: int = Field(gt=0)
    max_discount_pct: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), le=Decimal("90"))

    available_stock: int = Field(default=1, ge=0)
    production_time_days: int = Field(default=7, ge=0, le=365)


class ProductUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    clothing_category: str | None = Field(default=None, min_length=2, max_length=80)
    fabric_material: str | None = Field(default=None, min_length=2, max_length=80)
    textile_style: str | None = Field(default=None, max_length=100)
    region: str | None = Field(default=None, max_length=120)
    colour: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=3000)
    manufacturing_claim: str | None = Field(default=None, max_length=64)
    production_cost_paise: int | None = Field(default=None, ge=0)
    asking_price_paise: int | None = Field(default=None, gt=0)
    minimum_acceptable_price_paise: int | None = Field(default=None, gt=0)
    max_discount_pct: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("90"))
    available_stock: int | None = Field(default=None, ge=0)
    production_time_days: int | None = Field(default=None, ge=0, le=365)
    listing_status: Literal["draft", "published", "archived"] | None = None


class ProductImageResponse(BaseModel):
    id: int
    image_url: str
    content_type: str
    file_size_bytes: int
    width: int
    height: int
    is_primary: bool


class ProductPublicResponse(BaseModel):
    """Buyer-safe product response: omits private costs, floor price, and discount limits."""

    id: int
    artisan_id: int
    catalogue_reference_id: str | None
    name: str
    clothing_category: str
    fabric_material: str
    textile_style: str
    region: str
    colour: str
    description: str
    manufacturing_claim: str
    manufacturing_verification_status: str
    asking_price_paise: int
    available_stock: int
    production_time_days: int
    listing_status: str
    seller_name: str = ""
    seller_location: str = ""
    images: list[ProductImageResponse]


class ProductOwnerResponse(ProductPublicResponse):
    """Owner/Admin product response: includes private artisan pricing constraints."""

    production_cost_paise: int
    minimum_acceptable_price_paise: int
    max_discount_pct: Decimal
    minimum_permitted_price_paise: int
    reserved_stock: int
