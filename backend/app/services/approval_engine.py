"""Human-in-the-loop approval engine with payload hashing, expiry, and idempotent execution."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.ai_approval import ApprovalDecision, ApprovalRequest, SimulatedOutreach
from app.models.marketplace import (
    Negotiation,
    NegotiationOffer,
    Order,
    OrderEvent,
    OrderItem,
    Product,
    ProductInventory,
)
from app.services.business_rules import compute_minimum_permitted_price_paise


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def compute_record_version_hash(
    *,
    proposed_action: str,
    approving_user_id: int,
    product_id: int | None,
    buyer_profile_id: int | None,
    negotiation_id: int | None,
    offer_id: int | None,
    quantity: int,
    unit_price_paise: int,
    total_value_paise: int,
    conditions: str = "",
) -> str:
    payload = {
        "proposed_action": proposed_action,
        "approving_user_id": approving_user_id,
        "product_id": product_id,
        "buyer_profile_id": buyer_profile_id,
        "negotiation_id": negotiation_id,
        "offer_id": offer_id,
        "quantity": quantity,
        "unit_price_paise": unit_price_paise,
        "total_value_paise": total_value_paise,
        "conditions": conditions,
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def create_approval_request(
    db: Session,
    *,
    requesting_user_id: int,
    approving_user_id: int,
    proposed_action: str,
    product_id: int | None = None,
    buyer_profile_id: int | None = None,
    negotiation_id: int | None = None,
    offer_id: int | None = None,
    quantity: int = 1,
    unit_price_paise: int = 0,
    total_value_paise: int = 0,
    conditions: str = "",
    summary: str = "",
    expires_hours: int = 24,
) -> ApprovalRequest:
    version_hash = compute_record_version_hash(
        proposed_action=proposed_action,
        approving_user_id=approving_user_id,
        product_id=product_id,
        buyer_profile_id=buyer_profile_id,
        negotiation_id=negotiation_id,
        offer_id=offer_id,
        quantity=quantity,
        unit_price_paise=unit_price_paise,
        total_value_paise=total_value_paise,
        conditions=conditions,
    )
    req = ApprovalRequest(
        requesting_user_id=requesting_user_id,
        approving_user_id=approving_user_id,
        proposed_action=proposed_action,
        product_id=product_id,
        buyer_profile_id=buyer_profile_id,
        negotiation_id=negotiation_id,
        offer_id=offer_id,
        quantity=quantity,
        unit_price_paise=unit_price_paise,
        total_value_paise=total_value_paise,
        conditions=conditions,
        record_version_hash=version_hash,
        status="PENDING_APPROVAL",
        summary=summary,
        expires_at=utcnow() + timedelta(hours=expires_hours),
    )
    db.add(req)
    db.flush()
    return req


def _ensure_not_expired_and_pending(db: Session, req: ApprovalRequest) -> None:
    if req.status != "PENDING_APPROVAL":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request cannot be decided in status '{req.status}'",
        )
    exp = _as_utc(req.expires_at)
    if exp is not None and exp < utcnow():
        req.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Approval request has expired")


def _execute_approved_action(db: Session, req: ApprovalRequest, acting_user_id: int) -> str:
    """Revalidate all constraints (hash, stock, price floor) and execute atomically."""
    if req.proposed_action == "publish_listing":
        prod = db.get(Product, req.product_id)
        if prod is None or prod.is_deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        prod.listing_status = "published"
        return f"Published product_id={prod.id}"

    if req.proposed_action == "buyer_outreach":
        outreach = (
            db.query(SimulatedOutreach)
            .filter(SimulatedOutreach.approval_request_id == req.id)
            .first()
        )
        if outreach is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated outreach draft not found")
        prod = db.get(Product, outreach.product_id)
        if prod is None or prod.is_deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        min_perm = compute_minimum_permitted_price_paise(
            prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
        )
        if outreach.proposed_unit_price_paise < min_perm:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Outreach unit price violates current minimum permitted price",
            )
        now = utcnow()
        outreach.status = "SIMULATED_SENT"
        outreach.approved_at = now
        outreach.sent_at = now
        return f"Simulated outreach sent (outreach_id={outreach.id}, simulated=True)"

    if req.proposed_action == "negotiated_offer_acceptance":
        neg = db.get(Negotiation, req.negotiation_id)
        offer = db.get(NegotiationOffer, req.offer_id)
        prod = db.get(Product, req.product_id)
        if neg is None or offer is None or prod is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negotiation, offer, or product missing")
        min_perm = compute_minimum_permitted_price_paise(
            prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
        )
        if offer.unit_price_paise < min_perm:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Offer price is below current minimum permitted price",
            )
        inv = db.query(ProductInventory).filter(ProductInventory.product_id == prod.id).first()
        if inv is None or offer.offered_quantity > inv.available_stock:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insufficient stock for offer quantity")

        expected_hash = compute_record_version_hash(
            proposed_action=req.proposed_action,
            approving_user_id=req.approving_user_id,
            product_id=prod.id,
            buyer_profile_id=neg.buyer_profile_id,
            negotiation_id=neg.id,
            offer_id=offer.id,
            quantity=offer.offered_quantity,
            unit_price_paise=offer.unit_price_paise,
            total_value_paise=offer.total_amount_paise,
            conditions=req.conditions,
        )
        if expected_hash != req.record_version_hash:
            req.status = "CANCELLED"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Offer or terms changed after approval request was created; new approval required",
            )
        offer.offer_status = "APPROVED"
        neg.status = "accepted_approved"
        neg.agreed_unit_price_paise = offer.unit_price_paise
        neg.agreed_quantity = offer.offered_quantity
        return f"Negotiated offer approved (negotiation_id={neg.id}, offer_id={offer.id})"

    if req.proposed_action == "order_confirmation":
        order = db.query(Order).filter(Order.approval_request_id == req.id).first()
        if order is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated order not found")
        if order.status == "CONFIRMED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order is already confirmed")
        if order.status not in ("DRAFT", "PENDING_APPROVAL"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Order cannot be confirmed from status '{order.status}'",
            )
        if not order.buyer_accepted:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Buyer acceptance (real or simulated) is required before confirming order",
            )

        item = db.query(OrderItem).filter(OrderItem.order_id == order.id).first()
        prod = db.get(Product, item.product_id if item else req.product_id)
        if item is None or prod is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order item or product not found")

        # Revalidate record hash against current order terms
        current_hash = compute_record_version_hash(
            proposed_action=req.proposed_action,
            approving_user_id=req.approving_user_id,
            product_id=prod.id,
            buyer_profile_id=order.buyer_profile_id,
            negotiation_id=order.negotiation_id,
            offer_id=order.offer_id,
            quantity=item.quantity,
            unit_price_paise=item.unit_price_paise,
            total_value_paise=order.total_amount_paise,
            conditions=req.conditions,
        )
        if current_hash != req.record_version_hash:
            req.status = "CANCELLED"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order terms changed after approval request was generated; approval invalidated",
            )

        # Revalidate price limits after approval
        min_perm = compute_minimum_permitted_price_paise(
            prod.asking_price_paise, prod.minimum_acceptable_price_paise, prod.max_discount_pct
        )
        if item.unit_price_paise < min_perm:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Order unit price falls below current permitted minimum price",
            )

        # Atomic conditional inventory reservation to prevent overselling under concurrency
        res = db.execute(
            update(ProductInventory)
            .where(
                ProductInventory.product_id == prod.id,
                ProductInventory.available_stock >= item.quantity,
            )
            .values(
                available_stock=ProductInventory.available_stock - item.quantity,
                reserved_stock=ProductInventory.reserved_stock + item.quantity,
            )
        )
        if res.rowcount != 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Insufficient available stock to reserve for this order",
            )

        prev_status = order.status
        order.status = "CONFIRMED"
        db.add(
            OrderEvent(
                order_id=order.id,
                actor_user_id=acting_user_id,
                from_status=prev_status,
                to_status="CONFIRMED",
                note=f"Confirmed via approval_id={req.id}; reserved {item.quantity} units.",
                is_simulated=order.is_simulated,
            )
        )
        return f"Order {order.order_code} confirmed; reserved {item.quantity} units"

    return f"Approved action '{req.proposed_action}' recorded"


def decide_approval(
    db: Session,
    *,
    approval_id: int,
    acting_user_id: int,
    decision: str,  # APPROVED | REJECTED | CANCELLED | CHANGES_REQUESTED
    reason: str = "",
    idempotency_key: str | None = None,
) -> ApprovalRequest:
    req = db.get(ApprovalRequest, approval_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")

    if idempotency_key:
        dup = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.idempotency_key == idempotency_key, ApprovalRequest.id != req.id)
            .first()
        )
        if dup is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate idempotency key")
        if req.idempotency_key == idempotency_key and req.status == "EXECUTED":
            return req

    if decision == "CANCELLED":
        if acting_user_id not in (req.approving_user_id, req.requesting_user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to cancel this approval")
    elif acting_user_id != req.approving_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the designated approving user may decide this approval",
        )

    _ensure_not_expired_and_pending(db, req)

    now = utcnow()
    db.add(
        ApprovalDecision(
            approval_request_id=req.id,
            decided_by_user_id=acting_user_id,
            decision=decision,
            reason=reason.strip(),
        )
    )
    req.decision_reason = reason.strip()
    req.decided_at = now
    if idempotency_key:
        req.idempotency_key = idempotency_key

    if decision in ("REJECTED", "CANCELLED"):
        req.status = decision
        if req.proposed_action == "buyer_outreach":
            outreach = db.query(SimulatedOutreach).filter(SimulatedOutreach.approval_request_id == req.id).first()
            if outreach:
                outreach.status = "REJECTED"
        db.commit()
        db.refresh(req)
        return req

    if decision == "CHANGES_REQUESTED":
        req.status = "CANCELLED"
        req.execution_result = f"Changes requested: {reason.strip()}"
        db.commit()
        db.refresh(req)
        return req

    # decision == "APPROVED" -> execute bound action inside transaction
    try:
        exec_msg = _execute_approved_action(db, req, acting_user_id)
        req.status = "EXECUTED"
        req.executed_at = utcnow()
        req.execution_result = exec_msg
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        req_fail = db.get(ApprovalRequest, approval_id)
        if req_fail and req_fail.status == "PENDING_APPROVAL":
            req_fail.status = "EXECUTION_FAILED"
            req_fail.execution_result = str(exc)
            db.commit()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    db.refresh(req)
    return req
