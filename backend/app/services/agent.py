"""Artisan 'agent' copilot: drafts listings, suggests prices, prepares outreach, proposes counters.

Security invariant: creating an AgentAction NEVER mutates listings, prices, offers, or commissions.
Binding effects execute ONLY inside ``decide_agent_action(..., approve=True)`` called by the owning weaver.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, NotFound, Unprocessable
from app.models.agent_action import AgentAction
from app.models.enums import AgentActionKind, AgentActionStatus, ListingStatus, NegotiationStatus
from app.models.listing import Listing
from app.models.negotiation import Negotiation
from app.models.user import User
from app.services.audit import record_audit
from app.services.negotiation import add_counter_offer, assert_offer_within_bounds, effective_floor_paise

# Simple rule-based pricing baseline (paise per loom-day by material) until an ML/market model plugs in.
_MATERIAL_RATE_PAISE_PER_DAY: dict[str, int] = {
    "silk": 140_000,       # ₹1,400 / day
    "mulberry silk": 160_000,
    "tussar silk": 130_000,
    "zari silk": 180_000,
    "cotton": 75_000,      # ₹750 / day
    "khadi": 80_000,
    "linen": 95_000,
    "wool": 110_000,
}


def _suggest_pricing(material: str, lead_time_days: int) -> tuple[int, int, str]:
    rate = _MATERIAL_RATE_PAISE_PER_DAY.get(material.strip().lower(), 90_000)
    raw = rate * max(lead_time_days, 3)
    # Round suggested list price to nearest ₹100 (10_000 paise); floor at 88% of suggested list price.
    suggested = max(100_000, round(raw / 10_000) * 10_000)
    floor = max(90_000, (suggested * 8800) // 10_000)
    rationale = (
        f"Estimated {lead_time_days} loom-days for {material} at ₹{rate // 100}/day -> "
        f"list ₹{suggested // 100}, suggested floor ₹{floor // 100} (12% max discount)."
    )
    return suggested, floor, rationale


def propose_listing_draft(
    db: Session,
    *,
    weaver: User,
    craft_notes: str,
    material: str,
    weave_type: str,
    lead_time_days: int,
) -> AgentAction:
    price_paise, floor_paise, pricing_rationale = _suggest_pricing(material, lead_time_days)
    title = f"Handloom {weave_type.title() or 'Woven'} {material.title()} Piece".strip()
    payload: dict[str, Any] = {
        "title": title[:200],
        "description": f"Handwoven {material} ({weave_type}). Artisan notes: {craft_notes.strip()}",
        "material": material.strip(),
        "weave_type": weave_type.strip(),
        "lead_time_days": lead_time_days,
        "price_paise": price_paise,
        "price_floor_paise": floor_paise,
        "max_discount_bps": 1200,
    }
    act = AgentAction(
        weaver_id=weaver.id,
        kind=AgentActionKind.LISTING_DRAFT.value,
        payload=payload,
        rationale=pricing_rationale,
        status=AgentActionStatus.PROPOSED.value,
    )
    db.add(act)
    db.flush()
    record_audit(db, actor=weaver, action="agent.propose_listing", entity_type="agent_action", entity_id=act.id)
    db.commit()
    db.refresh(act)
    return act


def propose_price_suggestion(db: Session, *, weaver: User, listing_id: uuid.UUID) -> AgentAction:
    listing = db.get(Listing, listing_id)
    if not listing:
        raise NotFound("listing not found")
    if listing.weaver_id != weaver.id:
        raise Forbidden("you do not own this listing")

    suggested, floor, rationale = _suggest_pricing(listing.material, listing.lead_time_days)
    act = AgentAction(
        weaver_id=weaver.id,
        kind=AgentActionKind.PRICE_SUGGESTION.value,
        payload={
            "listing_id": str(listing.id),
            "price_paise": suggested,
            "price_floor_paise": floor,
            "max_discount_bps": 1200,
        },
        rationale=rationale,
        status=AgentActionStatus.PROPOSED.value,
    )
    db.add(act)
    db.flush()
    record_audit(db, actor=weaver, action="agent.propose_price", entity_type="agent_action", entity_id=act.id)
    db.commit()
    db.refresh(act)
    return act


def propose_outreach(db: Session, *, weaver: User, listing_id: uuid.UUID, buyer_segment: str) -> AgentAction:
    listing = db.get(Listing, listing_id)
    if not listing:
        raise NotFound("listing not found")
    if listing.weaver_id != weaver.id:
        raise Forbidden("you do not own this listing")
    if listing.status != ListingStatus.PUBLISHED.value:
        raise Unprocessable("listing must be published by the weaver before buyer outreach")

    msg = (
        f"Namaste — sharing '{listing.title}' ({listing.material}, {listing.lead_time_days}-day weave), "
        f"verified with WeaveID fabric fingerprint and milestone escrow, listed at ₹{listing.price_paise // 100}."
    )
    act = AgentAction(
        weaver_id=weaver.id,
        kind=AgentActionKind.OUTREACH.value,
        payload={"listing_id": str(listing.id), "buyer_segment": buyer_segment, "message": msg},
        rationale="Drafted outreach copy; nothing is sent unless you approve.",
        status=AgentActionStatus.PROPOSED.value,
    )
    db.add(act)
    db.flush()
    record_audit(db, actor=weaver, action="agent.propose_outreach", entity_type="agent_action", entity_id=act.id)
    db.commit()
    db.refresh(act)
    return act


def propose_counter_offer(db: Session, *, weaver: User, negotiation_id: uuid.UUID) -> AgentAction:
    neg = db.get(Negotiation, negotiation_id)
    if not neg:
        raise NotFound("negotiation not found")
    if neg.weaver_id != weaver.id:
        raise Forbidden("you do not own this negotiation")
    if neg.status != NegotiationStatus.OPEN.value or not neg.offers:
        raise Conflict("negotiation has no open offer to counter")

    listing = db.get(Listing, neg.listing_id)
    if not listing:
        raise NotFound("listing not found")

    buyer_last = neg.offers[-1].amount_paise
    floor = effective_floor_paise(listing)
    midpoint = (buyer_last + listing.price_paise) // 2
    proposed = min(listing.price_paise, max(floor, midpoint))
    assert_offer_within_bounds(listing, proposed)

    act = AgentAction(
        weaver_id=weaver.id,
        kind=AgentActionKind.COUNTER_OFFER.value,
        payload={
            "negotiation_id": str(neg.id),
            "amount_paise": proposed,
            "message": "Counter-offer from artisan workshop (materials + loom time).",
        },
        rationale=f"Midpoint bounded above your effective floor (₹{proposed // 100}). Requires your approval to send.",
        status=AgentActionStatus.PROPOSED.value,
    )
    db.add(act)
    db.flush()
    record_audit(db, actor=weaver, action="agent.propose_counter", entity_type="agent_action", entity_id=act.id)
    db.commit()
    db.refresh(act)
    return act


def decide_agent_action(db: Session, *, weaver: User, action_id: uuid.UUID, approve: bool) -> AgentAction:
    act = db.scalar(select(AgentAction).where(AgentAction.id == action_id).with_for_update())
    if not act:
        raise NotFound("agent action not found")
    if act.weaver_id != weaver.id:
        raise Forbidden("only the owning weaver can approve or reject an agent action")
    if act.status != AgentActionStatus.PROPOSED.value:
        raise Conflict("agent action has already been decided")

    now = datetime.now(UTC)
    act.decided_at = now

    if not approve:
        act.status = AgentActionStatus.REJECTED.value
        record_audit(
            db,
            actor=weaver,
            action="agent.reject",
            entity_type="agent_action",
            entity_id=act.id,
            from_state=AgentActionStatus.PROPOSED.value,
            to_state=act.status,
        )
        db.commit()
        db.refresh(act)
        return act

    p = act.payload
    result: dict[str, Any]

    if act.kind == AgentActionKind.LISTING_DRAFT.value:
        # Even after approving the draft proposal, the listing starts as DRAFT — publishing still needs
        # explicit listing approve + publish by the weaver.
        listing = Listing(
            weaver_id=weaver.id,
            title=p["title"],
            description=p["description"],
            material=p["material"],
            weave_type=p["weave_type"],
            lead_time_days=int(p["lead_time_days"]),
            price_paise=int(p["price_paise"]),
            price_floor_paise=int(p["price_floor_paise"]),
            max_discount_bps=int(p["max_discount_bps"]),
            status=ListingStatus.DRAFT.value,
        )
        db.add(listing)
        db.flush()
        result = {"listing_id": str(listing.id), "listing_status": listing.status}

    elif act.kind == AgentActionKind.PRICE_SUGGESTION.value:
        listing = db.get(Listing, uuid.UUID(p["listing_id"]))
        if not listing or listing.weaver_id != weaver.id:
            raise NotFound("listing not found")
        listing.price_paise = int(p["price_paise"])
        listing.price_floor_paise = int(p["price_floor_paise"])
        listing.max_discount_bps = int(p["max_discount_bps"])
        # Changing price resets status to APPROVED (weaver just approved this exact price; publish still explicit).
        listing.status = ListingStatus.APPROVED.value
        listing.approved_at = now
        listing.published_at = None
        listing.version += 1
        result = {"listing_id": str(listing.id), "price_paise": listing.price_paise, "status": listing.status}

    elif act.kind == AgentActionKind.COUNTER_OFFER.value:
        offer = add_counter_offer(
            db,
            actor=weaver,
            negotiation_id=uuid.UUID(p["negotiation_id"]),
            amount_paise=int(p["amount_paise"]),
            message=str(p["message"]),
            commit=False,
        )
        result = {"offer_id": str(offer.id), "amount_paise": offer.amount_paise}

    elif act.kind == AgentActionKind.OUTREACH.value:
        result = {"dispatched": True, "buyer_segment": p["buyer_segment"]}

    else:
        raise Unprocessable("unknown agent action kind")

    act.status = AgentActionStatus.EXECUTED.value
    act.result = result
    record_audit(
        db,
        actor=weaver,
        action="agent.approve_execute",
        entity_type="agent_action",
        entity_id=act.id,
        from_state=AgentActionStatus.PROPOSED.value,
        to_state=act.status,
        meta={"kind": act.kind, "result": result},
    )
    db.commit()
    db.refresh(act)
    return act
