"""Catalogue API routes (fixed facet routes registered before dynamic /{catalogue_id})."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.marketplace import CatalogueItem, Product
from app.schemas.catalogue import (
    CatalogueDetailResponse,
    CatalogueFacetsResponse,
    CatalogueItemResponse,
    CatalogueListResponse,
    CatalogueMatchingArtisanProduct,
)

router = APIRouter(prefix="/api/catalogue", tags=["catalogue"])


def _to_item_response(item: CatalogueItem) -> CatalogueItemResponse:
    norm_path = item.image_path.lstrip("/")
    return CatalogueItemResponse(
        id=item.id,
        name=item.name,
        region=item.region,
        gender=item.gender,
        collection=item.collection,
        category=item.category,
        image_path=norm_path,
        image_url=f"/{norm_path}",
        status=item.status,
        is_ai_generated=item.is_ai_generated,
        manufacturing_method=item.manufacturing_method,
        origin_verified=item.origin_verified,
        image_format=item.image_format,
        image_width=item.image_width,
        image_height=item.image_height,
        source_batch=item.source_batch,
        reference_price_paise=item.reference_price_paise,
        min_reference_price_paise=item.min_reference_price_paise,
        max_reference_price_paise=item.max_reference_price_paise,
        currency=item.currency,
        pricing_source=item.pricing_source,
        pricing_status=item.pricing_status,
        fabric_material=item.fabric_material,
        textile_style=item.textile_style,
        description=item.description,
    )


@router.get("", response_model=CatalogueListResponse)
def list_catalogue(
    q: str | None = Query(default=None, max_length=120),
    region: str | None = Query(default=None, max_length=120),
    gender: str | None = Query(default=None, max_length=32),
    collection: str | None = Query(default=None, max_length=64),
    category: str | None = Query(default=None, max_length=64),
    sort: str | None = Query(default="id_asc", max_length=32),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> CatalogueListResponse:
    query = db.query(CatalogueItem)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        query = query.filter(
            CatalogueItem.name.ilike(pattern)
            | CatalogueItem.region.ilike(pattern)
            | CatalogueItem.category.ilike(pattern)
            | CatalogueItem.collection.ilike(pattern)
            | CatalogueItem.fabric_material.ilike(pattern)
            | CatalogueItem.textile_style.ilike(pattern)
        )
    if region and region.strip():
        query = query.filter(CatalogueItem.region.ilike(region.strip()))
    if gender and gender.strip():
        query = query.filter(CatalogueItem.gender.ilike(gender.strip()))
    if collection and collection.strip():
        col_clean = collection.strip().lower()
        if col_clean == "everyday":
            query = query.filter(
                CatalogueItem.collection.in_(
                    ["everyday_sarees", "everyday_womenswear", "everyday_menswear"]
                )
            )
        elif col_clean == "regional":
            query = query.filter(
                CatalogueItem.collection.in_(
                    ["regional_state", "regional_union_territory"]
                )
            )
        else:
            query = query.filter(CatalogueItem.collection.ilike(col_clean))
    if category and category.strip():
        query = query.filter(CatalogueItem.category.ilike(category.strip()))

    sort_key = (sort or "id_asc").strip().lower()
    if sort_key == "price_asc":
        order_col = CatalogueItem.reference_price_paise.asc()
    elif sort_key == "price_desc":
        order_col = CatalogueItem.reference_price_paise.desc()
    elif sort_key == "name_asc":
        order_col = CatalogueItem.name.asc()
    else:
        order_col = CatalogueItem.id.asc()

    total = query.count()
    items = (
        query.order_by(order_col, CatalogueItem.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return CatalogueListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[_to_item_response(item) for item in items],
    )


@router.get("/regions", response_model=CatalogueFacetsResponse)
def list_regions(db: Session = Depends(get_db)) -> CatalogueFacetsResponse:
    rows = db.scalars(select(CatalogueItem.region).distinct().order_by(CatalogueItem.region.asc())).all()
    return CatalogueFacetsResponse(values=[r for r in rows if r])


@router.get("/categories", response_model=CatalogueFacetsResponse)
def list_categories(db: Session = Depends(get_db)) -> CatalogueFacetsResponse:
    rows = db.scalars(select(CatalogueItem.category).distinct().order_by(CatalogueItem.category.asc())).all()
    return CatalogueFacetsResponse(values=[r for r in rows if r])


@router.get("/collections", response_model=CatalogueFacetsResponse)
def list_collections(db: Session = Depends(get_db)) -> CatalogueFacetsResponse:
    rows = db.scalars(select(CatalogueItem.collection).distinct().order_by(CatalogueItem.collection.asc())).all()
    return CatalogueFacetsResponse(values=[r for r in rows if r])


@router.get("/{catalogue_id}", response_model=CatalogueDetailResponse)
def get_catalogue_item(catalogue_id: str, db: Session = Depends(get_db)) -> CatalogueDetailResponse:
    item = db.get(CatalogueItem, catalogue_id.strip().upper())
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Catalogue item not found")

    # Related items prioritizing same category + collection / region
    candidates = (
        db.query(CatalogueItem)
        .filter(
            CatalogueItem.id != item.id,
            (CatalogueItem.category == item.category)
            | (CatalogueItem.collection == item.collection)
            | (CatalogueItem.region == item.region),
        )
        .order_by(CatalogueItem.id.asc())
        .limit(24)
        .all()
    )
    candidates.sort(
        key=lambda c: (
            -(int(c.category == item.category) * 3 + int(c.collection == item.collection) * 2 + int(c.region == item.region)),
            c.id,
        )
    )
    related = [_to_item_response(c) for c in candidates[:6]]

    # Find matching published artisan products safely (buyer-safe public fields only)
    keywords = [w for w in item.name.lower().split() if len(w) > 3 and w not in ("saree", "kurta", "shirt")]
    art_rows = (
        db.query(Product)
        .options(joinedload(Product.artisan), joinedload(Product.images), joinedload(Product.inventory))
        .filter(Product.is_deleted.is_(False), Product.listing_status == "published")
        .order_by(Product.id.desc())
        .all()
    )
    matching_prods: list[CatalogueMatchingArtisanProduct] = []
    for p in art_rows:
        hay = f"{p.name} {p.textile_style} {p.clothing_category} {p.region}".lower()
        if (
            p.catalogue_reference_id == item.id
            or (item.region.lower() != "unspecified" and item.region.lower() in hay)
            or any(k in hay for k in keywords)
        ):
            matching_prods.append(
                CatalogueMatchingArtisanProduct(
                    id=p.id,
                    name=p.name,
                    asking_price_paise=p.asking_price_paise,
                    available_stock=p.inventory.available_stock if p.inventory else 0,
                    region=p.region,
                    seller_name=p.artisan.display_name if p.artisan else "WeaveID Artisan",
                    image_url=(f"/storage/product_images/{p.images[0].file_path.lstrip('/')}" if p.images else None),
                )
            )
            if len(matching_prods) >= 4:
                break

    base = _to_item_response(item)
    return CatalogueDetailResponse(
        **base.model_dump(),
        related_items=related,
        matching_artisan_products=matching_prods,
    )
