"""Bounded price negotiation. Enforces weaver floor & max-discount invariants in code."""

from __future__ import annotations

import math
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, NotFound, Unprocessable
from app.models.commission import Commission
from app.models.enums import EscrowState, FingerprintStatus, ListingStatus, NegotiationStatus, Role
from app.models.fingerprint import Fingerprint
from app.models.listing import Listing
from app.models.negotiation import Negotiation, Offer
from app.models.user import User
from app.services.audit import record_audit
from app.services.escrow.service import compute_tranches


def effective_floor_paise(listing: Listing) -> int:
    min_after_discount = math.ceil(listing.price_paise * (10_000 - listing.max_discount_bps) / 10_000)
    return max(listing.price_floor_paise, min_after_discount)


def assert_offer_within_bounds(listing: Listing, amount_paise: int) -> None:
    if amount_paise > listing.price_paise:
        raise Unprocessable("offer cannot exceed the listed price", code="offer_above_list_price")
    if amount_paise < effective_floor_paise(listing):
        # Intentionally do not echo the weaver's private floor back to the caller.
        raise Unprocessable("offer is below the minimum acceptable threshold", code="offer_below_floor")


def get_negotiation_for_party(db: Session, negotiation_id: uuid.UUID, user: User) -> Negotiation:
    neg = db.get(Negotiation, negotiation_id)
    if not neg:
        raise NotFound("negotiation not found")
    if user.role != Role.ADMIN.value and user.id not in (neg.buyer_id, neg.weaver_id):
        raise Forbidden("you are not a party to this negotiation")
    return neg


def start_negotiation(
    db: Session, *, buyer: User, listing_id: uuid.UUID, initial_offer_paise: int, message: str
) -> Negotiation:
    listing = db.get(Listing, listing_id)
    if not listing or listing.status != ListingStatus.PUBLISHED.value:
        raise NotFound("published listing not found")
    if listing.weaver_id == buyer.id:
        raise Unprocessable("cannot negotiate on your own listing")

    assert_offer_within_bounds(listing, initial_offer_paise)

    neg = Negotiation(
        listing_id=listing.id,
        buyer_id=buyer.id,
        weaver_id=listing.weaver_id,
        status=NegotiationStatus.OPEN.value,
    )
    db.add(neg)
    db.flush()
    db.add(Offer(negotiation_id=neg.id, by_user_id=buyer.id, amount_paise=initial_offer_paise, message=message))
    record_audit(
        db,
        actor=buyer,
        action="negotiation.start",
        entity_type="negotiation",
        entity_id=neg.id,
        to_state=neg.status,
        meta={"listing_id": str(listing.id), "offer_paise": initial_offer_paise},
    )
    db.commit()
    db.refresh(neg)
    return neg


def add_counter_offer(
    db: Session,
    *,
    actor: User,
    negotiation_id: uuid.UUID,
    amount_paise: int,
    message: str,
    commit: bool = True,
) -> Offer:
    neg = db.scalar(select(Negotiation).where(Negotiation.id == negotiation_id).with_for_update())
    if not neg:
        raise NotFound("negotiation not found")
    if actor.id not in (neg.buyer_id, neg.weaver_id):
        raise Forbidden("you are not a party to this negotiation")
    if neg.status != NegotiationStatus.OPEN.value:
        raise Conflict("negotiation is no longer open")

    listing = db.get(Listing, neg.listing_id)
    if not listing:
        raise NotFound("listing not found")
    assert_offer_within_bounds(listing, amount_paise)

    offer = Offer(negotiation_id=neg.id, by_user_id=actor.id, amount_paise=amount_paise, message=message)
    db.add(offer)
    db.flush()
    record_audit(
        db,
        actor=actor,
        action="negotiation.offer",
        entity_type="negotiation",
        entity_id=neg.id,
        from_state=neg.status,
        to_state=neg.status,
        meta={"amount_paise": amount_paise},
    )
    if commit:
        db.commit()
        db.refresh(offer)
    return offer


def weaver_accept_negotiation(
    db: Session, *, weaver: User, negotiation_id: uuid.UUID
) -> tuple[Negotiation, Commission]:
    """Only the owning weaver can convert a negotiation into a binding Commission."""
    neg = db.scalar(select(Negotiation).where(Negotiation.id == negotiation_id).with_for_update())
    if not neg:
        raise NotFound("negotiation not found")
    if neg.weaver_id != weaver.id:
        raise Forbidden("only the listing's weaver can approve a negotiated order")
    if neg.status != NegotiationStatus.OPEN.value:
        raise Conflict("negotiation is no longer open")
    if not neg.offers:
        raise Conflict("negotiation has no offers")

    listing = db.get(Listing, neg.listing_id)
    if not listing:
        raise NotFound("listing not found")

    agreed = neg.offers[-1].amount_paise
    # Re-verify bounds at acceptance time in case listing parameters changed.
    assert_offer_within_bounds(listing, agreed)

    neg.status = NegotiationStatus.ACCEPTED.value
    neg.agreed_price_paise = agreed

    fp = db.scalar(
        select(Fingerprint)
        .where(Fingerprint.listing_id == listing.id, Fingerprint.status == FingerprintStatus.ACTIVE.value)
        .order_by(Fingerprint.created_at.desc())
    )
    yarn, final = compute_tranches(agreed)
    commission = Commission(
        listing_id=listing.id,
        negotiation_id=neg.id,
        buyer_id=neg.buyer_id,
        weaver_id=neg.weaver_id,
        fingerprint_id=fp.id if fp else None,
        total_paise=agreed,
        yarn_tranche_paise=yarn,
        final_tranche_paise=final,
        state=EscrowState.CREATED.value,
    )
    db.add(commission)
    db.flush()

    record_audit(
        db,
        actor=weaver,
        action="negotiation.accept",
        entity_type="negotiation",
        entity_id=neg.id,
        from_state=NegotiationStatus.OPEN.value,
        to_state=neg.status,
        meta={"agreed_price_paise": agreed, "commission_id": str(commission.id)},
    )
    record_audit(
        db,
        actor=weaver,
        action="commission.create_from_negotiation",
        entity_type="commission",
        entity_id=commission.id,
        to_state=commission.state,
        meta={"total_paise": agreed, "negotiation_id": str(neg.id)},
    )
    db.commit()
    db.refresh(neg)
    db.refresh(commission)
    return neg, commission


def reject_negotiation(db: Session, *, actor: User, negotiation_id: uuid.UUID) -> Negotiation:
    neg = db.scalar(select(Negotiation).where(Negotiation.id == negotiation_id).with_for_update())
    if not neg:
        raise NotFound("negotiation not found")
    if actor.id not in (neg.buyer_id, neg.weaver_id):
        raise Forbidden("you are not a party to this negotiation")
    if neg.status != NegotiationStatus.OPEN.value:
        raise Conflict("negotiation is no longer open")
    neg.status = NegotiationStatus.REJECTED.value
    record_audit(
        db,
        actor=actor,
        action="negotiation.reject",
        entity_type="negotiation",
        entity_id=neg.id,
        from_state=NegotiationStatus.OPEN.value,
        to_state=neg.status,
    )
    db.commit()
    db.refresh(neg)
    return neg
