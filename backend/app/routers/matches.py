"""Deterministic buyer matching routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.marketplace import BuyerMatch, BuyerRequirement, Product
from app.models.user import BuyerProfile, User
from app.schemas.business import MatchResponse, ScoreBreakdown
from app.security.deps import require_roles
from app.services.matching_engine import generate_and_persist_matches

router = APIRouter(tags=["buyer-matching"])


def _load_owned_product(db: Session, product_id: int, user: User) -> Product:
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan), joinedload(Product.inventory))
        .filter(Product.id == product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if user.role.name != "admin" and prod.artisan.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to match buyers for this product")
    return prod


def _to_match_response(db: Session, m: BuyerMatch, prod: Product) -> MatchResponse:
    bp = db.get(BuyerProfile, m.buyer_profile_id)
    req = db.get(BuyerRequirement, m.buyer_requirement_id)
    loc = ", ".join(p for p in (bp.city if bp else "", bp.state if bp else "") if p) or "Unknown"
    is_stale = m.is_stale or (
        m.product_snapshot_updated_at is not None and prod.updated_at > m.product_snapshot_updated_at
    )
    return MatchResponse(
        match_id=m.id,
        product_id=m.product_id,
        buyer_profile_id=bp.id if bp else 0,
        buyer_code=bp.external_buyer_code if bp else None,
        buyer_name=bp.business_or_buyer_name if bp else "Unknown",
        location=loc,
        buyer_type=bp.buyer_type if bp else "unknown",
        requested_product=req.product_category if req else "unknown",
        budget_min_paise=req.budget_min_paise if req else 0,
        budget_max_paise=req.budget_max_paise if req else 0,
        required_quantity_min=req.quantity_min if req else 0,
        required_quantity_max=req.quantity_max if req else 0,
        proposed_quantity=m.proposed_quantity,
        proposed_unit_price_paise=m.suggested_unit_price_paise,
        estimated_order_value_paise=m.estimated_order_value_paise,
        compatibility_score=m.compatibility_score,
        score_breakdown=ScoreBreakdown(
            product_and_style=m.score_product,
            fabric=m.score_fabric,
            price=m.score_price,
            quantity=m.score_quantity,
            manufacturing=m.score_manufacturing,
        ),
        eligibility_status=m.eligibility_status,
        explanation=m.rationale,
        conditional_requirements=m.conditional_requirements,
        is_stale=is_stale,
        is_simulated=m.is_simulated,
        created_at=m.created_at,
    )


@router.post("/api/products/{product_id}/matches", response_model=list[MatchResponse], status_code=status.HTTP_201_CREATED)
def run_product_buyer_matching(
    product_id: int,
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> list[MatchResponse]:
    prod = _load_owned_product(db, product_id, current_user)
    matches = generate_and_persist_matches(db, prod)
    return [_to_match_response(db, m, prod) for m in matches]


@router.get("/api/products/{product_id}/matches", response_model=list[MatchResponse])
def list_product_matches(
    product_id: int,
    include_ineligible: bool = False,
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> list[MatchResponse]:
    prod = _load_owned_product(db, product_id, current_user)
    q = db.query(BuyerMatch).filter(BuyerMatch.product_id == prod.id, BuyerMatch.is_stale.is_(False))
    if not include_ineligible:
        q = q.filter(BuyerMatch.eligibility_status != "INELIGIBLE")
    rows = q.order_by(BuyerMatch.id.asc()).all()
    return [_to_match_response(db, m, prod) for m in rows]


@router.get("/api/matches/{match_id}", response_model=MatchResponse)
def get_match_detail(
    match_id: int,
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> MatchResponse:
    m = db.get(BuyerMatch, match_id)
    if m is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match record not found")
    prod = _load_owned_product(db, m.product_id, current_user)
    return _to_match_response(db, m, prod)
