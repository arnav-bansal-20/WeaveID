"""Pricing and offer-validation routes with strict role-specific confidential field protection."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database import get_db
from app.models.marketplace import Product
from app.models.user import User
from app.schemas.business import (
    OfferValidateBuyerResponse,
    OfferValidateOwnerResponse,
    OfferValidateRequest,
    PricingCalculateRequest,
    PricingOwnerResponse,
    PricingPublicResponse,
)
from app.security.deps import get_current_user
from app.services.business_rules import validate_offer_price
from app.services.pricing_engine import calculate_pricing_breakdown

router = APIRouter(prefix="/api/pricing", tags=["pricing"])


@router.post("/calculate", response_model=PricingOwnerResponse | PricingPublicResponse)
def calculate_pricing(
    payload: PricingCalculateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    is_owner_or_admin = False
    if payload.product_id is not None:
        prod = (
            db.query(Product)
            .options(joinedload(Product.artisan))
            .filter(Product.id == payload.product_id, Product.is_deleted.is_(False))
            .first()
        )
        if prod is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        is_owner_or_admin = current_user.role.name == "admin" or prod.artisan.user_id == current_user.id
        if not is_owner_or_admin and prod.listing_status != "published":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Listing is not published")

        unit_price = payload.unit_price_paise or prod.asking_price_paise
        cost = prod.production_cost_paise
        asking = prod.asking_price_paise
        floor = prod.minimum_acceptable_price_paise
        disc = prod.max_discount_pct
    else:
        if current_user.role.name not in ("artisan", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Direct cost-based pricing calculation requires artisan or admin role",
            )
        if (
            payload.unit_price_paise is None
            or payload.production_cost_paise is None
            or payload.asking_price_paise is None
            or payload.minimum_acceptable_price_paise is None
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide product_id or full unit_price_paise, production_cost_paise, asking_price_paise, and minimum_acceptable_price_paise",
            )
        is_owner_or_admin = True
        unit_price = payload.unit_price_paise
        cost = payload.production_cost_paise
        asking = payload.asking_price_paise
        floor = payload.minimum_acceptable_price_paise
        disc = payload.max_discount_pct if payload.max_discount_pct is not None else Decimal("0.00")

    comm_bps = payload.commission_rate_bps if payload.commission_rate_bps is not None else settings.default_commission_bps
    try:
        bd = calculate_pricing_breakdown(
            unit_price_paise=unit_price,
            quantity=payload.quantity,
            production_cost_paise=cost,
            asking_price_paise=asking,
            minimum_acceptable_price_paise=floor,
            max_discount_pct=disc,
            commission_rate_bps=comm_bps,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    if is_owner_or_admin:
        return PricingOwnerResponse(
            unit_price_paise=bd.unit_price_paise,
            quantity=bd.quantity,
            gross_sales_paise=bd.gross_sales_paise,
            commission_rate_bps=bd.commission_rate_bps,
            platform_commission_paise=bd.platform_commission_paise,
            estimated_artisan_net_receipt_paise=bd.estimated_artisan_net_receipt_paise,
            commission_note=bd.commission_note,
            total_production_cost_paise=bd.total_production_cost_paise,
            estimated_artisan_profit_paise=bd.estimated_artisan_profit_paise,
            discount_amount_paise=bd.discount_amount_paise,
            minimum_permitted_unit_price_paise=bd.minimum_permitted_unit_price_paise,
            is_within_permitted_range=bd.is_within_permitted_range,
        )

    return PricingPublicResponse(
        unit_price_paise=bd.unit_price_paise,
        quantity=bd.quantity,
        gross_sales_paise=bd.gross_sales_paise,
        commission_rate_bps=bd.commission_rate_bps,
        platform_commission_paise=bd.platform_commission_paise,
        estimated_artisan_net_receipt_paise=bd.estimated_artisan_net_receipt_paise,
        commission_note=bd.commission_note,
    )


@router.post("/validate-offer", response_model=OfferValidateOwnerResponse | OfferValidateBuyerResponse)
def validate_offer_endpoint(
    payload: OfferValidateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan))
        .filter(Product.id == payload.product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    is_owner_or_admin = current_user.role.name == "admin" or prod.artisan.user_id == current_user.id
    if not is_owner_or_admin and prod.listing_status != "published":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Listing is not published")

    ok, min_permitted = validate_offer_price(
        offered_unit_price_paise=payload.offered_unit_price_paise,
        asking_price_paise=prod.asking_price_paise,
        minimum_acceptable_price_paise=prod.minimum_acceptable_price_paise,
        max_discount_pct=prod.max_discount_pct,
    )

    reason = (
        "Offer is within permitted pricing range."
        if ok
        else "Offer is below the artisan's permitted pricing constraints."
    )

    if is_owner_or_admin:
        return OfferValidateOwnerResponse(
            product_id=prod.id,
            offered_unit_price_paise=payload.offered_unit_price_paise,
            quantity=payload.quantity,
            is_acceptable=ok,
            reason=reason,
            minimum_permitted_unit_price_paise=min_permitted,
        )

    # Never expose minimum_permitted_unit_price_paise to buyers!
    return OfferValidateBuyerResponse(
        product_id=prod.id,
        offered_unit_price_paise=payload.offered_unit_price_paise,
        quantity=payload.quantity,
        is_acceptable=ok,
        reason=reason,
    )
