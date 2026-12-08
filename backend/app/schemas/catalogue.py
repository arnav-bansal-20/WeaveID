"""Catalogue reference API schemas with DB-backed pricing and details."""

from __future__ import annotations

from pydantic import BaseModel


class CatalogueItemResponse(BaseModel):
    id: str
    name: str
    region: str
    gender: str
    collection: str
    category: str
    image_path: str
    image_url: str
    status: str
    is_ai_generated: bool
    manufacturing_method: str
    origin_verified: bool
    image_format: str
    image_width: int
    image_height: int
    source_batch: str = ""
    reference_price_paise: int
    min_reference_price_paise: int
    max_reference_price_paise: int
    currency: str
    pricing_source: str
    pricing_status: str
    fabric_material: str
    textile_style: str
    description: str


class CatalogueMatchingArtisanProduct(BaseModel):
    id: int
    name: str
    asking_price_paise: int
    available_stock: int
    region: str
    seller_name: str
    image_url: str | None = None


class CatalogueDetailResponse(CatalogueItemResponse):
    related_items: list[CatalogueItemResponse] = []
    matching_artisan_products: list[CatalogueMatchingArtisanProduct] = []


class CatalogueListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[CatalogueItemResponse]


class CatalogueFacetsResponse(BaseModel):
    values: list[str]
