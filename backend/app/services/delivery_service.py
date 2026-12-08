"""Dispatch, fingerprint locking, delivery confirmation, and fabric verification integration."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.authentication import FabricFingerprint, VerificationRecord
from app.models.escrow import EscrowAccount, EscrowMilestone, OrderDelivery
from app.models.marketplace import Order, OrderEvent
from app.models.user import BuyerProfile, User
from app.services.escrow_service import transition_escrow_status
from app.services.fingerprint_service import FabricFingerprintEngine
from app.services.ledger_service import append_ledger_event


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def dispatch_order_with_fingerprint(
    db: Session,
    *,
    order: Order,
    actor_user: User,
    shipping_reference: str,
    courier_name: str,
    expected_delivery_date: str,
    final_product_evidence_note: str,
    fingerprint_id: int | None = None,
) -> OrderDelivery:
    if order.status not in ("IN_PRODUCTION", "READY_FOR_DISPATCH"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order cannot be dispatched from status '{order.status}'",
        )

    delivery = db.query(OrderDelivery).filter(OrderDelivery.order_id == order.id).first()
    if delivery is not None and delivery.fingerprint_locked:
        if fingerprint_id is not None and fingerprint_id != delivery.registered_fingerprint_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Registered fabric fingerprint is locked after dispatch and cannot be substituted",
            )

    item_prod_id = order.items[0].product_id if order.items else None
    if fingerprint_id is not None:
        fp = db.get(FabricFingerprint, fingerprint_id)
        if fp is None or fp.product_id != item_prod_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Fingerprint does not belong to this order's product",
            )

    if delivery is None:
        delivery = OrderDelivery(order_id=order.id)
        db.add(delivery)

    if fingerprint_id is not None:
        delivery.registered_fingerprint_id = fingerprint_id
    delivery.fingerprint_locked = delivery.registered_fingerprint_id is not None
    delivery.dispatched_by_user_id = actor_user.id
    delivery.dispatch_date = utcnow()
    delivery.shipping_reference = shipping_reference.strip()
    delivery.courier_name = courier_name.strip()
    delivery.expected_delivery_date = expected_delivery_date.strip()
    delivery.final_product_evidence_note = final_product_evidence_note.strip()

    prev_status = order.status
    order.status = "DISPATCHED"
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=actor_user.id,
            from_status=prev_status,
            to_status="DISPATCHED",
            note=f"Dispatched ref={delivery.shipping_reference}, fingerprint_id={delivery.registered_fingerprint_id}",
            is_simulated=order.is_simulated,
        )
    )

    escrow = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    if escrow is not None and escrow.status in ("FUNDED", "IN_PROGRESS"):
        transition_escrow_status(escrow, "AWAITING_DELIVERY_VERIFICATION")
        append_ledger_event(
            db,
            escrow=escrow,
            event_type="PRODUCT_DISPATCHED",
            actor_user_id=actor_user.id,
            actor_role=actor_user.role.name,
            amount_paise=0,
            previous_balance_paise=escrow.remaining_balance_paise,
            new_balance_paise=escrow.remaining_balance_paise,
            payload={
                "shipping_reference": delivery.shipping_reference,
                "fingerprint_id": delivery.registered_fingerprint_id,
            },
        )

    db.commit()
    db.refresh(delivery)
    return delivery


def confirm_delivery_receipt(
    db: Session,
    *,
    order: Order,
    actor_user: User,
) -> OrderDelivery:
    if order.status not in ("DISPATCHED", "DELIVERED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Delivery receipt can only be confirmed after dispatch (current: '{order.status}')",
        )
    delivery = db.query(OrderDelivery).filter(OrderDelivery.order_id == order.id).first()
    if delivery is None:
        delivery = OrderDelivery(order_id=order.id)
        db.add(delivery)

    delivery.receipt_confirmed = True
    delivery.receipt_confirmed_by_user_id = actor_user.id
    delivery.receipt_confirmed_at = utcnow()

    if order.status == "DISPATCHED":
        order.status = "DELIVERED"
        db.add(
            OrderEvent(
                order_id=order.id,
                actor_user_id=actor_user.id,
                from_status="DISPATCHED",
                to_status="DELIVERED",
                note="Delivery receipt confirmed by buyer.",
                is_simulated=order.is_simulated,
            )
        )

    escrow = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    if escrow is not None:
        append_ledger_event(
            db,
            escrow=escrow,
            event_type="DELIVERY_CONFIRMED",
            actor_user_id=actor_user.id,
            actor_role=actor_user.role.name,
            amount_paise=0,
            previous_balance_paise=escrow.remaining_balance_paise,
            new_balance_paise=escrow.remaining_balance_paise,
            payload={"order_id": order.id},
        )

    db.commit()
    db.refresh(delivery)
    return delivery


def verify_delivery_fabric(
    db: Session,
    *,
    order: Order,
    actor_user: User,
    raw_bytes: bytes,
    filename: str | None,
    fp_engine: FabricFingerprintEngine,
) -> tuple[OrderDelivery, VerificationRecord]:
    delivery = db.query(OrderDelivery).filter(OrderDelivery.order_id == order.id).first()
    if delivery is None or delivery.registered_fingerprint_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No registered fabric fingerprint is associated with this order",
        )
    fp = db.get(FabricFingerprint, delivery.registered_fingerprint_id)
    if fp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registered fingerprint not found")

    rec = fp_engine.verify_fabric(
        db=db,
        fp=fp,
        submitted_by_user_id=actor_user.id,
        raw_bytes=raw_bytes,
        filename=filename,
    )

    delivery.latest_verification_id = rec.id
    delivery.verification_status = rec.outcome

    escrow = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    if escrow is not None:
        m3 = (
            db.query(EscrowMilestone)
            .filter(EscrowMilestone.escrow_account_id == escrow.id, EscrowMilestone.milestone_type == "FINAL_DELIVERY")
            .first()
        )
        if m3 is not None:
            m3.verification_status = rec.outcome
        append_ledger_event(
            db,
            escrow=escrow,
            event_type="FABRIC_VERIFICATION_COMPLETED",
            actor_user_id=actor_user.id,
            actor_role=actor_user.role.name,
            amount_paise=0,
            previous_balance_paise=escrow.remaining_balance_paise,
            new_balance_paise=escrow.remaining_balance_paise,
            related_milestone_id=m3.id if m3 else None,
            payload={
                "verification_id": rec.id,
                "outcome": rec.outcome,
                "note": "Visual fabric verification does not independently prove handloom origin or delivery.",
            },
        )

    db.commit()
    db.refresh(delivery)
    return delivery, rec


def accept_delivery(
    db: Session,
    *,
    order: Order,
    actor_user: User,
    manual_review_approved: bool = False,
    manual_review_note: str = "",
) -> OrderDelivery:
    bp = db.get(BuyerProfile, order.buyer_profile_id)
    if actor_user.role.name != "admin":
        if bp is None or bp.is_simulated or bp.user_id != actor_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the authenticated buyer (or admin for simulated orders) may accept delivery",
            )

    delivery = db.query(OrderDelivery).filter(OrderDelivery.order_id == order.id).first()
    if delivery is None or not delivery.receipt_confirmed:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Delivery receipt must be confirmed first")

    if delivery.verification_status != "MATCH":
        if manual_review_approved and actor_user.role.name == "admin":
            delivery.manual_review_outcome = "APPROVED_MANUAL_REVIEW"
            delivery.manual_review_note = manual_review_note.strip()
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Fabric verification status '{delivery.verification_status}' does not permit automatic delivery acceptance. "
                    "Upload clearer matching photos, open a dispute, or record an administrator manual review."
                ),
            )

    delivery.delivery_accepted = True
    delivery.delivery_accepted_by_user_id = actor_user.id
    delivery.delivery_accepted_at = utcnow()

    escrow = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    if escrow is not None and escrow.status in ("AWAITING_DELIVERY_VERIFICATION", "IN_PROGRESS"):
        transition_escrow_status(escrow, "AWAITING_FINAL_APPROVAL")
        m3 = (
            db.query(EscrowMilestone)
            .filter(EscrowMilestone.escrow_account_id == escrow.id, EscrowMilestone.milestone_type == "FINAL_DELIVERY")
            .first()
        )
        if m3 is not None and m3.evidence_submission_status == "NONE":
            m3.evidence_submission_status = "APPROVED"
            m3.evidence_ref = f"verification_id={delivery.latest_verification_id}"
            m3.submitted_at = utcnow()

    db.commit()
    db.refresh(delivery)
    return delivery
