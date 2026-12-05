"""Product and inventory management routes with strict pricing privacy and ownership enforcement."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database import get_db
from app.models.ai_approval import ApprovalRequest
from app.models.marketplace import CatalogueItem, Product, ProductImage, ProductInventory
from app.models.user import ArtisanProfile, User
from app.schemas.product import (
    ProductCreateRequest,
    ProductImageResponse,
    ProductOwnerResponse,
    ProductPublicResponse,
    ProductUpdateRequest,
)
from app.security.deps import get_optional_user, require_roles
from app.services.business_rules import (
    compute_minimum_permitted_price_paise,
    validate_listing_publication,
)
from app.services.image_storage import save_validated_product_image

router = APIRouter(prefix="/api/products", tags=["products"])


def _to_image_response(img: ProductImage) -> ProductImageResponse:
    return ProductImageResponse(
        id=img.id,
        image_url=f"/storage/product_images/{img.file_path.lstrip('/')}",
        content_type=img.content_type,
        file_size_bytes=img.file_size_bytes,
        width=img.width,
        height=img.height,
        is_primary=img.is_primary,
    )


def _seller_meta(prod: Product) -> tuple[str, str]:
    if not prod.artisan:
        return "WeaveID Artisan", prod.region
    loc = ", ".join(p for p in (prod.artisan.village_or_town, prod.artisan.state) if p and p.strip())
    return prod.artisan.display_name, (loc or prod.region)


def _to_public_response(prod: Product) -> ProductPublicResponse:
    inv = prod.inventory
    seller_name, seller_loc = _seller_meta(prod)
    return ProductPublicResponse(
        id=prod.id,
        artisan_id=prod.artisan_id,
        catalogue_reference_id=prod.catalogue_reference_id,
        name=prod.name,
        clothing_category=prod.clothing_category,
        fabric_material=prod.fabric_material,
        textile_style=prod.textile_style,
        region=prod.region,
        colour=prod.colour,
        description=prod.description,
        manufacturing_claim=prod.manufacturing_claim,
        manufacturing_verification_status=prod.manufacturing_verification_status,
        asking_price_paise=prod.asking_price_paise,
        available_stock=inv.available_stock if inv else 0,
        production_time_days=inv.production_time_days if inv else 0,
        listing_status=prod.listing_status,
        seller_name=seller_name,
        seller_location=seller_loc,
        images=[_to_image_response(i) for i in prod.images],
    )


def _to_owner_response(prod: Product) -> ProductOwnerResponse:
    inv = prod.inventory
    seller_name, seller_loc = _seller_meta(prod)
    min_permitted = compute_minimum_permitted_price_paise(
        asking_price_paise=prod.asking_price_paise,
        minimum_acceptable_price_paise=prod.minimum_acceptable_price_paise,
        max_discount_pct=prod.max_discount_pct,
    )
    return ProductOwnerResponse(
        id=prod.id,
        artisan_id=prod.artisan_id,
        catalogue_reference_id=prod.catalogue_reference_id,
        name=prod.name,
        clothing_category=prod.clothing_category,
        fabric_material=prod.fabric_material,
        textile_style=prod.textile_style,
        region=prod.region,
        colour=prod.colour,
        description=prod.description,
        manufacturing_claim=prod.manufacturing_claim,
        manufacturing_verification_status=prod.manufacturing_verification_status,
        asking_price_paise=prod.asking_price_paise,
        available_stock=inv.available_stock if inv else 0,
        production_time_days=inv.production_time_days if inv else 0,
        listing_status=prod.listing_status,
        seller_name=seller_name,
        seller_location=seller_loc,
        images=[_to_image_response(i) for i in prod.images],
        production_cost_paise=prod.production_cost_paise,
        minimum_acceptable_price_paise=prod.minimum_acceptable_price_paise,
        max_discount_pct=prod.max_discount_pct,
        minimum_permitted_price_paise=min_permitted,
        reserved_stock=inv.reserved_stock if inv else 0,
    )


def _get_artisan_for_user(db: Session, user: User) -> ArtisanProfile:
    artisan = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == user.id).first()
    if artisan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artisan profile not found")
    return artisan


def _load_product_or_404(db: Session, product_id: int) -> Product:
    prod = (
        db.query(Product)
        .options(joinedload(Product.images), joinedload(Product.inventory), joinedload(Product.artisan))
        .filter(Product.id == product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return prod


@router.post("", response_model=ProductOwnerResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreateRequest,
    current_user: User = Depends(require_roles("artisan")),
    db: Session = Depends(get_db),
) -> ProductOwnerResponse:
    if payload.minimum_acceptable_price_paise > payload.asking_price_paise:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Minimum acceptable price cannot exceed asking price",
        )
    if payload.catalogue_reference_id:
        if db.get(CatalogueItem, payload.catalogue_reference_id.strip().upper()) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced catalogue item not found",
            )

    artisan = _get_artisan_for_user(db, current_user)
    prod = Product(
        artisan_id=artisan.id,
        catalogue_reference_id=payload.catalogue_reference_id.strip().upper()
        if payload.catalogue_reference_id
        else None,
        name=payload.name.strip(),
        clothing_category=payload.clothing_category.strip(),
        fabric_material=payload.fabric_material.strip(),
        textile_style=payload.textile_style.strip(),
        region=payload.region.strip(),
        colour=payload.colour.strip(),
        description=payload.description.strip(),
        manufacturing_claim=payload.manufacturing_claim.strip(),
        manufacturing_verification_status="unverified",
        production_cost_paise=payload.production_cost_paise,
        asking_price_paise=payload.asking_price_paise,
        minimum_acceptable_price_paise=payload.minimum_acceptable_price_paise,
        max_discount_pct=payload.max_discount_pct,
        listing_status="draft",  # Always starts as draft until explicit approval
        is_deleted=False,
    )
    db.add(prod)
    db.flush()
    db.add(
        ProductInventory(
            product_id=prod.id,
            available_stock=payload.available_stock,
            reserved_stock=0,
            production_time_days=payload.production_time_days,
        )
    )
    db.commit()
    return _to_owner_response(_load_product_or_404(db, prod.id))


@router.get("", response_model=list[ProductOwnerResponse] | list[ProductPublicResponse])
def list_products(
    mine: bool = Query(default=False),
    q: str | None = Query(default=None, max_length=120),
    region: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=80),
    fabric: str | None = Query(default=None, max_length=80),
    style: str | None = Query(default=None, max_length=100),
    max_price_paise: int | None = Query(default=None, gt=0),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Product)
        .options(joinedload(Product.images), joinedload(Product.inventory), joinedload(Product.artisan))
        .filter(Product.is_deleted.is_(False))
    )
    if q and q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            Product.name.ilike(pat)
            | Product.fabric_material.ilike(pat)
            | Product.textile_style.ilike(pat)
            | Product.region.ilike(pat)
        )
    if region and region.strip():
        query = query.filter(Product.region.ilike(f"%{region.strip()}%"))
    if category and category.strip():
        query = query.filter(Product.clothing_category.ilike(f"%{category.strip()}%"))
    if fabric and fabric.strip():
        query = query.filter(Product.fabric_material.ilike(f"%{fabric.strip()}%"))
    if style and style.strip():
        query = query.filter(Product.textile_style.ilike(f"%{style.strip()}%"))
    if max_price_paise is not None:
        query = query.filter(Product.asking_price_paise <= max_price_paise)

    if mine:
        if current_user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
        role_name = current_user.role.name
        if role_name == "admin":
            return [_to_owner_response(p) for p in query.order_by(Product.id.desc()).all()]
        if role_name != "artisan":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only artisans have personal listings")
        artisan = _get_artisan_for_user(db, current_user)
        prods = query.filter(Product.artisan_id == artisan.id).order_by(Product.id.desc()).all()
        return [_to_owner_response(p) for p in prods]

    published = (
        query.filter(Product.listing_status == "published")
        .order_by(Product.id.desc())
        .all()
    )
    return [_to_public_response(p) for p in published]


@router.get("/{product_id}", response_model=ProductOwnerResponse | ProductPublicResponse)
def get_product(
    product_id: int,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    prod = _load_product_or_404(db, product_id)
    is_owner_or_admin = bool(
        current_user is not None
        and (current_user.role.name == "admin" or prod.artisan.user_id == current_user.id)
    )
    if is_owner_or_admin:
        return _to_owner_response(prod)

    if prod.listing_status != "published":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Listing is not published")
    return _to_public_response(prod)


@router.patch("/{product_id}", response_model=ProductOwnerResponse)
def update_product(
    product_id: int,
    payload: ProductUpdateRequest,
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> ProductOwnerResponse:
    prod = _load_product_or_404(db, product_id)
    if current_user.role.name != "admin" and prod.artisan.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to edit this product")

    updates = payload.model_dump(exclude_unset=True)
    new_asking = updates.get("asking_price_paise", prod.asking_price_paise)
    new_floor = updates.get("minimum_acceptable_price_paise", prod.minimum_acceptable_price_paise)
    if new_floor > new_asking:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Minimum acceptable price cannot exceed asking price",
        )

    if updates.get("listing_status") == "published":
        approval = (
            db.query(ApprovalRequest)
            .filter(
                ApprovalRequest.product_id == prod.id,
                ApprovalRequest.approving_user_id == prod.artisan.user_id,
                ApprovalRequest.proposed_action == "publish_listing",
                ApprovalRequest.status.in_(("APPROVED", "EXECUTED")),
            )
            .order_by(ApprovalRequest.id.desc())
            .first()
        )
        try:
            validate_listing_publication(
                has_explicit_backend_approval=approval is not None,
                approval_status=approval.status if approval else None,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    inv_fields = {}
    for k in ("available_stock", "production_time_days"):
        if k in updates:
            inv_fields[k] = updates.pop(k)

    for k, v in updates.items():
        setattr(prod, k, v.strip() if isinstance(v, str) else v)

    if inv_fields and prod.inventory is not None:
        for k, v in inv_fields.items():
            setattr(prod.inventory, k, v)

    db.commit()
    return _to_owner_response(_load_product_or_404(db, prod.id))


@router.delete("/{product_id}", status_code=status.HTTP_200_OK)
def soft_delete_product(
    product_id: int,
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    prod = _load_product_or_404(db, product_id)
    if current_user.role.name != "admin" and prod.artisan.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to archive this product")
    prod.is_deleted = True
    prod.listing_status = "archived"
    db.commit()
    return {"id": prod.id, "listing_status": "archived", "deleted": True}


@router.post("/{product_id}/images", response_model=ProductImageResponse, status_code=status.HTTP_201_CREATED)
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProductImageResponse:
    prod = _load_product_or_404(db, product_id)
    if current_user.role.name != "admin" and prod.artisan.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to upload images")

    saved = await save_validated_product_image(
        upload=file,
        target_dir=settings.product_images_dir,
        product_id=prod.id,
        max_bytes=settings.max_image_upload_bytes,
    )
    img = ProductImage(
        product_id=prod.id,
        file_path=str(saved["file_path"]),
        original_filename=str(saved["original_filename"]),
        content_type=str(saved["content_type"]),
        file_size_bytes=int(saved["file_size_bytes"]),
        width=int(saved["width"]),
        height=int(saved["height"]),
        sha256=str(saved["sha256"]),
        is_primary=len(prod.images) == 0,
    )
    db.add(img)
    db.commit()
    db.refresh(img)
    return _to_image_response(img)
