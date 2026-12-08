"""Simulated buyer outreach workflow (never sends real emails/SMS or discloses private floors)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.ai_approval import SimulatedOutreach
from app.models.marketplace import BuyerMatch, Product
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.schemas.business import OutreachDraftCreateRequest, SimulatedOutreachResponse
from app.security.deps import require_roles
from app.services.approval_engine import create_approval_request
from app.services.business_rules import compute_minimum_permitted_price_paise

router = APIRouter(prefix="/api/outreach", tags=["simulated-outreach"])


def _to_response(o: SimulatedOutreach) -> SimulatedOutreachResponse:
    return SimulatedOutreachResponse(
        id=o.id,
        artisan_id=o.artisan_id,
        product_id=o.product_id,
        buyer_profile_id=o.buyer_profile_id,
        match_id=o.match_id,
        approval_request_id=o.approval_request_id,
        proposed_quantity=o.proposed_quantity,
        proposed_unit_price_paise=o.proposed_unit_price_paise,
        draft_message=o.draft_message,
        status=o.status,
        is_simulated=o.is_simulated,
        created_at=o.created_at,
        approved_at=o.approved_at,
        sent_at=o.sent_at,
    )


@router.post("/drafts", response_model=SimulatedOutreachResponse, status_code=status.HTTP_201_CREATED)
def create_outreach_draft(
    payload: OutreachDraftCreateRequest,
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> SimulatedOutreachResponse:
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan), joinedload(Product.inventory))
        .filter(Product.id == payload.product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if current_user.role.name != "admin" and prod.artisan.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this product")

    bp = db.get(BuyerProfile, payload.buyer_profile_id)
    if bp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer profile not found")

    if payload.match_id is not None:
        m = db.get(BuyerMatch, payload.match_id)
        if m is None or m.product_id != prod.id or m.buyer_profile_id != bp.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match record not found")

    avail = prod.inventory.available_stock if prod.inventory else 0
    if payload.proposed_quantity > avail:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Proposed outreach quantity exceeds available stock")

    min_perm = compute_minimum_permitted_price_paise(
        prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
    )
    if payload.proposed_unit_price_paise < min_perm:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Proposed price below permitted minimum")

    # Compose draft containing ONLY verified product facts (never cost or floor price!)
    verified_claim_note = (
        f"Manufacturing verification: {prod.manufacturing_verification_status} (claim: {prod.manufacturing_claim})"
    )
    sim_banner = "[SIMULATED BUYER OUTREACH - NO REAL MESSAGE SENT] " if bp.is_simulated else ""
    draft_msg = (
        f"{sim_banner}Namaste {bp.business_or_buyer_name},\n"
        f"WeaveID artisan {prod.artisan.display_name} ({prod.region}) is offering {payload.proposed_quantity} units of "
        f"{prod.name} ({prod.clothing_category}, {prod.fabric_material}, {prod.textile_style}) at INR "
        f"{payload.proposed_unit_price_paise / 100:.2f} per unit.\n"
        f"Description: {prod.description or 'Handcrafted regional textile listing.'}\n"
        f"{verified_claim_note}."
    )

    outreach = SimulatedOutreach(
        artisan_id=prod.artisan_id,
        product_id=prod.id,
        buyer_profile_id=bp.id,
        match_id=payload.match_id,
        proposed_quantity=payload.proposed_quantity,
        proposed_unit_price_paise=payload.proposed_unit_price_paise,
        draft_message=draft_msg,
        status="PENDING_APPROVAL",
        is_simulated=bp.is_simulated,
    )
    db.add(outreach)
    db.flush()

    app_req = create_approval_request(
        db,
        requesting_user_id=current_user.id,
        approving_user_id=prod.artisan.user_id,
        proposed_action="buyer_outreach",
        product_id=prod.id,
        buyer_profile_id=bp.id,
        quantity=payload.proposed_quantity,
        unit_price_paise=payload.proposed_unit_price_paise,
        total_value_paise=payload.proposed_quantity * payload.proposed_unit_price_paise,
        conditions=f"simulated={bp.is_simulated}",
        summary=f"Approve simulated outreach to {bp.external_buyer_code or bp.business_or_buyer_name}",
    )
    outreach.approval_request_id = app_req.id
    db.commit()
    db.refresh(outreach)
    return _to_response(outreach)


@router.get("", response_model=list[SimulatedOutreachResponse])
def list_outreaches(
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> list[SimulatedOutreachResponse]:
    q = db.query(SimulatedOutreach)
    if current_user.role.name != "admin":
        art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if art is None:
            return []
        q = q.filter(SimulatedOutreach.artisan_id == art.id)
    return [_to_response(o) for o in q.order_by(SimulatedOutreach.id.desc()).all()]


@router.get("/{outreach_id}", response_model=SimulatedOutreachResponse)
def get_outreach(
    outreach_id: int,
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> SimulatedOutreachResponse:
    o = db.get(SimulatedOutreach, outreach_id)
    if o is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Outreach record not found")
    if current_user.role.name != "admin":
        art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if art is None or o.artisan_id != art.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    return _to_response(o)
