"""Negotiation workflow routes with immutable offer history and strict price-floor enforcement."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.marketplace import BuyerMatch, Negotiation, NegotiationOffer, Product
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.schemas.business import (
    ApprovalCardResponse,
    NegotiationActionNote,
    NegotiationCreateRequest,
    NegotiationOfferRequest,
    NegotiationOfferResponse,
    NegotiationResponse,
)
from app.security.deps import get_current_user
from app.services.approval_engine import create_approval_request
from app.services.business_rules import compute_minimum_permitted_price_paise, validate_offer_price

router = APIRouter(prefix="/api/negotiations", tags=["negotiations"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _offer_to_schema(o: NegotiationOffer) -> NegotiationOfferResponse:
    return NegotiationOfferResponse(
        offer_id=o.id,
        negotiation_id=o.negotiation_id,
        product_id=o.product_id,
        offered_quantity=o.offered_quantity,
        unit_price_paise=o.unit_price_paise,
        total_amount_paise=o.total_amount_paise,
        offering_party=o.offering_party,
        offer_status=o.offer_status,
        note=o.note,
        created_at=o.created_at,
    )


def _neg_to_schema(n: Negotiation) -> NegotiationResponse:
    offers = sorted(n.offers, key=lambda o: o.id)
    return NegotiationResponse(
        id=n.id,
        product_id=n.product_id,
        buyer_profile_id=n.buyer_profile_id,
        match_id=n.match_id,
        requested_quantity=n.requested_quantity,
        initial_asking_price_paise=n.initial_asking_price_paise,
        offered_unit_price_paise=n.offered_unit_price_paise,
        counter_unit_price_paise=n.counter_unit_price_paise,
        current_unit_price_paise=n.current_unit_price_paise,
        agreed_unit_price_paise=n.agreed_unit_price_paise,
        agreed_quantity=n.agreed_quantity,
        status=n.status,
        is_simulated=n.is_simulated,
        expires_at=n.expires_at,
        created_at=n.created_at,
        offers=[_offer_to_schema(o) for o in offers],
    )


def _authorize_participant(db: Session, user: User, neg: Negotiation) -> tuple[Product, str]:
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan), joinedload(Product.inventory))
        .filter(Product.id == neg.product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if user.role.name == "admin":
        return prod, "admin"
    if prod.artisan.user_id == user.id:
        return prod, "artisan"
    bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
    if bp is not None and bp.id == neg.buyer_profile_id:
        return prod, "buyer"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this negotiation")


@router.post("", response_model=NegotiationResponse, status_code=status.HTTP_201_CREATED)
def create_negotiation(
    payload: NegotiationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NegotiationResponse:
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan), joinedload(Product.inventory))
        .filter(Product.id == payload.product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    avail = prod.inventory.available_stock if prod.inventory else 0
    if payload.requested_quantity > avail:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Requested quantity ({payload.requested_quantity}) exceeds available stock ({avail})",
        )

    role = current_user.role.name
    if role == "buyer":
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if bp is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer profile not found")
        if prod.listing_status != "published":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot negotiate on unpublished draft")
    elif role in ("artisan", "admin"):
        if role == "artisan" and prod.artisan.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this product")
        if payload.buyer_profile_id is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="buyer_profile_id is required")
        bp = db.get(BuyerProfile, payload.buyer_profile_id)
        if bp is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer profile not found")
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized role")

    match_req_id = None
    if payload.match_id is not None:
        m = db.get(BuyerMatch, payload.match_id)
        if m is None or m.product_id != prod.id or m.buyer_profile_id != bp.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match record not found for product/buyer")
        if m.is_stale or (m.product_snapshot_updated_at is not None and prod.updated_at > m.product_snapshot_updated_at):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Match snapshot is stale; re-run POST /api/products/{product_id}/matches first",
            )
        if m.eligibility_status == "INELIGIBLE":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot open negotiation from an INELIGIBLE match")
        match_req_id = m.buyer_requirement_id

    init_price = payload.initial_offer_paise or prod.asking_price_paise
    ok, _min_perm = validate_offer_price(
        init_price, prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
    )
    initial_offer_status = "PENDING" if ok else "REJECTED_OUT_OF_BOUNDS"

    neg = Negotiation(
        product_id=prod.id,
        buyer_profile_id=bp.id,
        buyer_requirement_id=match_req_id,
        match_id=payload.match_id,
        requested_quantity=payload.requested_quantity,
        initial_asking_price_paise=prod.asking_price_paise,
        offered_unit_price_paise=init_price,
        counter_unit_price_paise=None,
        current_unit_price_paise=init_price if ok else prod.asking_price_paise,
        status="open",
        expires_at=_utcnow() + timedelta(hours=payload.expires_hours),
        is_simulated=bp.is_simulated,
    )
    db.add(neg)
    db.flush()

    party = "artisan" if role == "artisan" else ("simulated_buyer" if bp.is_simulated else "buyer")
    db.add(
        NegotiationOffer(
            negotiation_id=neg.id,
            product_id=prod.id,
            offered_quantity=payload.requested_quantity,
            unit_price_paise=init_price,
            total_amount_paise=init_price * payload.requested_quantity,
            offering_party=party,
            actor_user_id=current_user.id,
            offer_status=initial_offer_status,
            note="Initial negotiation opening offer" if ok else "Opening offer rejected (below permitted pricing range)",
        )
    )
    db.commit()
    return _neg_to_schema(
        db.query(Negotiation).options(joinedload(Negotiation.offers)).filter(Negotiation.id == neg.id).first()
    )


@router.get("", response_model=list[NegotiationResponse])
def list_negotiations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NegotiationResponse]:
    q = db.query(Negotiation).options(joinedload(Negotiation.offers))
    if current_user.role.name == "admin":
        rows = q.order_by(Negotiation.id.desc()).all()
    elif current_user.role.name == "artisan":
        art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if art is None:
            return []
        rows = (
            q.join(Product, Product.id == Negotiation.product_id)
            .filter(Product.artisan_id == art.id)
            .order_by(Negotiation.id.desc())
            .all()
        )
    elif current_user.role.name == "buyer":
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if bp is None:
            return []
        rows = q.filter(Negotiation.buyer_profile_id == bp.id).order_by(Negotiation.id.desc()).all()
    else:
        return []
    return [_neg_to_schema(r) for r in rows]


@router.get("/{negotiation_id}", response_model=NegotiationResponse)
def get_negotiation(
    negotiation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NegotiationResponse:
    neg = (
        db.query(Negotiation)
        .options(joinedload(Negotiation.offers))
        .filter(Negotiation.id == negotiation_id)
        .first()
    )
    if neg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation not found")
    _authorize_participant(db, current_user, neg)
    return _neg_to_schema(neg)


@router.post("/{negotiation_id}/offers", response_model=NegotiationOfferResponse, status_code=status.HTTP_201_CREATED)
def submit_buyer_offer(
    negotiation_id: int,
    payload: NegotiationOfferRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NegotiationOfferResponse:
    neg = db.query(Negotiation).options(joinedload(Negotiation.offers)).filter(Negotiation.id == negotiation_id).first()
    if neg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation not found")
    prod, actor_role = _authorize_participant(db, current_user, neg)
    if neg.status not in ("open", "countered"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Negotiation is '{neg.status}'")
    if neg.expires_at and neg.expires_at.replace(tzinfo=timezone.utc) < _utcnow():
        neg.status = "expired"
        db.commit()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Negotiation has expired")

    avail = prod.inventory.available_stock if prod.inventory else 0
    if payload.offered_quantity > avail:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Offered quantity ({payload.offered_quantity}) exceeds available stock ({avail})",
        )

    ok, _min_perm = validate_offer_price(
        payload.unit_price_paise, prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
    )

    party = "simulated_buyer" if (neg.is_simulated and actor_role == "artisan") else "buyer"
    offer_status = "PENDING" if ok else "REJECTED_OUT_OF_BOUNDS"
    note = payload.note.strip()
    if not ok:
        note = (note + " | " if note else "") + "Rejected automatically: unit price is below artisan's permitted pricing range."

    offer = NegotiationOffer(
        negotiation_id=neg.id,
        product_id=prod.id,
        offered_quantity=payload.offered_quantity,
        unit_price_paise=payload.unit_price_paise,
        total_amount_paise=payload.unit_price_paise * payload.offered_quantity,
        offering_party=party,
        actor_user_id=current_user.id,
        offer_status=offer_status,
        note=note,
    )
    db.add(offer)
    neg.offered_unit_price_paise = payload.unit_price_paise
    neg.requested_quantity = payload.offered_quantity
    if ok:
        neg.current_unit_price_paise = payload.unit_price_paise
        neg.status = "open"
    db.commit()
    db.refresh(offer)
    return _offer_to_schema(offer)


@router.post("/{negotiation_id}/counteroffer", response_model=NegotiationOfferResponse, status_code=status.HTTP_201_CREATED)
def submit_artisan_counteroffer(
    negotiation_id: int,
    payload: NegotiationOfferRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NegotiationOfferResponse:
    neg = db.query(Negotiation).options(joinedload(Negotiation.offers)).filter(Negotiation.id == negotiation_id).first()
    if neg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation not found")
    prod, actor_role = _authorize_participant(db, current_user, neg)
    if actor_role not in ("artisan", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the owning artisan may send a counteroffer")

    avail = prod.inventory.available_stock if prod.inventory else 0
    if payload.offered_quantity > avail:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Counteroffer quantity exceeds available stock")

    min_perm = compute_minimum_permitted_price_paise(
        prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
    )
    if payload.unit_price_paise < min_perm:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Counteroffer cannot be below minimum permitted price ({min_perm} paise)",
        )

    for prev in neg.offers:
        if prev.offer_status == "PENDING":
            prev.offer_status = "COUNTERED"

    offer = NegotiationOffer(
        negotiation_id=neg.id,
        product_id=prod.id,
        offered_quantity=payload.offered_quantity,
        unit_price_paise=payload.unit_price_paise,
        total_amount_paise=payload.unit_price_paise * payload.offered_quantity,
        offering_party="artisan",
        actor_user_id=current_user.id,
        offer_status="PENDING",
        note=payload.note.strip() or "Artisan counteroffer",
    )
    db.add(offer)
    neg.counter_unit_price_paise = payload.unit_price_paise
    neg.current_unit_price_paise = payload.unit_price_paise
    neg.requested_quantity = payload.offered_quantity
    neg.status = "countered"
    db.commit()
    db.refresh(offer)
    return _offer_to_schema(offer)


@router.post("/{negotiation_id}/request-acceptance", response_model=ApprovalCardResponse, status_code=status.HTTP_201_CREATED)
def request_offer_acceptance(
    negotiation_id: int,
    payload: NegotiationActionNote,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalCardResponse:
    neg = db.query(Negotiation).options(joinedload(Negotiation.offers)).filter(Negotiation.id == negotiation_id).first()
    if neg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation not found")
    prod, _role = _authorize_participant(db, current_user, neg)

    valid_offers = [o for o in sorted(neg.offers, key=lambda x: x.id) if o.offer_status == "PENDING"]
    if not valid_offers:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No valid pending offer exists to request acceptance for",
        )
    latest = valid_offers[-1]
    ok, _min_perm = validate_offer_price(
        latest.unit_price_paise, prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
    )
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Latest offer violates artisan permitted minimum price",
        )

    latest.offer_status = "ACCEPTED_PENDING_APPROVAL"
    app_req = create_approval_request(
        db,
        requesting_user_id=current_user.id,
        approving_user_id=prod.artisan.user_id,
        proposed_action="negotiated_offer_acceptance",
        product_id=prod.id,
        buyer_profile_id=neg.buyer_profile_id,
        negotiation_id=neg.id,
        offer_id=latest.id,
        quantity=latest.offered_quantity,
        unit_price_paise=latest.unit_price_paise,
        total_value_paise=latest.total_amount_paise,
        conditions=payload.note.strip(),
        summary=f"Accept negotiated offer #{latest.id}: {latest.offered_quantity} units at INR {latest.unit_price_paise/100:.2f}",
    )
    neg.status = "pending_approval"
    db.commit()
    db.refresh(app_req)
    return ApprovalCardResponse(
        approval_id=app_req.id,
        approval_type=app_req.proposed_action,
        requesting_user_id=app_req.requesting_user_id,
        approving_user_id=app_req.approving_user_id,
        product_id=app_req.product_id,
        buyer_profile_id=app_req.buyer_profile_id,
        negotiation_id=app_req.negotiation_id,
        offer_id=app_req.offer_id,
        proposed_quantity=app_req.quantity,
        proposed_unit_price_paise=app_req.unit_price_paise,
        proposed_total_value_paise=app_req.total_value_paise,
        conditions=app_req.conditions,
        summary=app_req.summary,
        status=app_req.status,
        record_version_hash=app_req.record_version_hash,
        decision_reason=app_req.decision_reason,
        execution_result=app_req.execution_result,
        created_at=app_req.created_at,
        expires_at=app_req.expires_at,
        decided_at=app_req.decided_at,
        executed_at=app_req.executed_at,
    )


@router.post("/{negotiation_id}/reject", response_model=NegotiationResponse)
def reject_negotiation(
    negotiation_id: int,
    payload: NegotiationActionNote,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NegotiationResponse:
    neg = db.query(Negotiation).options(joinedload(Negotiation.offers)).filter(Negotiation.id == negotiation_id).first()
    if neg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation not found")
    _authorize_participant(db, current_user, neg)
    for o in neg.offers:
        if o.offer_status in ("PENDING", "ACCEPTED_PENDING_APPROVAL"):
            o.offer_status = "REJECTED"
            if payload.note:
                o.note = (o.note + " | " if o.note else "") + f"Rejected: {payload.note.strip()}"
    neg.status = "rejected"
    db.commit()
    db.refresh(neg)
    return _neg_to_schema(neg)


@router.get("/{negotiation_id}/history", response_model=list[NegotiationOfferResponse])
def get_negotiation_history(
    negotiation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NegotiationOfferResponse]:
    neg = db.query(Negotiation).options(joinedload(Negotiation.offers)).filter(Negotiation.id == negotiation_id).first()
    if neg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation not found")
    _authorize_participant(db, current_user, neg)
    return [_offer_to_schema(o) for o in sorted(neg.offers, key=lambda x: x.id)]
