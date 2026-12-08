"""Dispute freezing, evidence submission, and authorized refund/resolution service."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.ai_approval import ApprovalRequest
from app.models.escrow import (
    Dispute,
    DisputeEvidence,
    EscrowAccount,
    EscrowMilestone,
    LocalNotification,
)
from app.models.marketplace import Order, OrderEvent, ProductInventory
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.services.approval_engine import create_approval_request, decide_approval
from app.services.escrow_service import transition_escrow_status
from app.services.ledger_service import append_ledger_event, reconcile_escrow_account


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _notify_participants(db: Session, *, order: Order, escrow: EscrowAccount, title: str, message: str) -> None:
    user_ids: set[int] = set()
    art = db.get(ArtisanProfile, order.artisan_id)
    if art is not None:
        user_ids.add(art.user_id)
    bp = db.get(BuyerProfile, order.buyer_profile_id)
    if bp is not None and bp.user_id is not None:
        user_ids.add(bp.user_id)
    for uid in user_ids:
        db.add(
            LocalNotification(
                user_id=uid,
                title=title,
                message=message,
                related_order_id=order.id,
                related_escrow_id=escrow.id,
            )
        )


def open_dispute_and_freeze(
    db: Session,
    *,
    order: Order,
    escrow: EscrowAccount,
    raised_by: User,
    reason: str,
    description: str,
) -> Dispute:
    if escrow.status in ("COMPLETED", "REFUNDED", "CANCELLED", "CREATED", "AWAITING_FUNDING"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot open dispute in escrow status '{escrow.status}'",
        )

    dispute = Dispute(
        order_id=order.id,
        escrow_account_id=escrow.id,
        raised_by_user_id=raised_by.id,
        reason=reason.strip(),
        description=description.strip(),
        status="OPEN",
    )
    db.add(dispute)
    db.flush()

    if escrow.status not in ("FROZEN", "DISPUTED"):
        transition_escrow_status(escrow, "DISPUTED")

    # Freeze all unreleased milestones (preserve already RELEASED milestones)
    unreleased = (
        db.query(EscrowMilestone)
        .filter(
            EscrowMilestone.escrow_account_id == escrow.id,
            EscrowMilestone.release_status == "UNRELEASED",
        )
        .all()
    )
    for m in unreleased:
        m.status = "FROZEN"
        m.record_version += 1

    prev_ord = order.status
    order.status = "DISPUTED"
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=raised_by.id,
            from_status=prev_ord,
            to_status="DISPUTED",
            note=f"Dispute #{dispute.id} opened: {reason.strip()}",
            is_simulated=order.is_simulated,
        )
    )

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="DISPUTE_OPENED",
        actor_user_id=raised_by.id,
        actor_role=raised_by.role.name,
        amount_paise=0,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        payload={"dispute_id": dispute.id, "reason": reason.strip()},
    )
    append_ledger_event(
        db,
        escrow=escrow,
        event_type="ESCROW_FROZEN",
        actor_user_id=raised_by.id,
        actor_role=raised_by.role.name,
        amount_paise=escrow.remaining_balance_paise,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        payload={"dispute_id": dispute.id, "frozen_balance_paise": escrow.remaining_balance_paise},
    )

    _notify_participants(
        db,
        order=order,
        escrow=escrow,
        title=f"Dispute Opened on Order {order.order_code}",
        message=f"Unreleased escrow balance ({escrow.remaining_balance_paise} paise) frozen pending review.",
    )

    db.commit()
    db.refresh(dispute)
    return dispute


def resolve_dispute(
    db: Session,
    *,
    dispute: Dispute,
    resolver: User,
    outcome: str,  # RESUME_WORKFLOW | REFUND_UNRELEASED | PARTIAL_ALLOCATION
    notes: str,
    refund_to_buyer_paise: int = 0,
    release_to_artisan_paise: int = 0,
    commission_paise: int = 0,
) -> Dispute:
    if resolver.role.name != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized administrator may resolve financial disputes",
        )
    if dispute.status in ("RESOLVED", "CLOSED"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Dispute is already resolved")

    escrow = db.get(EscrowAccount, dispute.escrow_account_id)
    order = db.get(Order, dispute.order_id)
    if escrow is None or order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Escrow or order not found")

    if refund_to_buyer_paise < 0 or release_to_artisan_paise < 0 or commission_paise < 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Amounts cannot be negative")

    # Create and execute explicit dispute-resolution approval record
    app_req = create_approval_request(
        db,
        requesting_user_id=resolver.id,
        approving_user_id=resolver.id,
        proposed_action="dispute_resolution",
        buyer_profile_id=escrow.buyer_profile_id,
        quantity=1,
        unit_price_paise=escrow.remaining_balance_paise,
        total_value_paise=escrow.remaining_balance_paise,
        conditions=f"dispute_id={dispute.id};outcome={outcome}",
        summary=f"Resolve dispute #{dispute.id} with outcome {outcome}",
    )
    app_req.escrow_id = escrow.id
    app_req.dispute_id = dispute.id
    db.flush()

    decide_approval(
        db,
        approval_id=app_req.id,
        acting_user_id=resolver.id,
        decision="APPROVED",
        reason=notes,
    )

    rem = escrow.remaining_balance_paise
    if outcome == "RESUME_WORKFLOW":
        unreleased = (
            db.query(EscrowMilestone)
            .filter(
                EscrowMilestone.escrow_account_id == escrow.id,
                EscrowMilestone.release_status == "UNRELEASED",
            )
            .order_by(EscrowMilestone.sequence_order.asc())
            .all()
        )
        first_unreleased = True
        for m in unreleased:
            if first_unreleased:
                m.status = "AVAILABLE"
                first_unreleased = False
            else:
                m.status = "LOCKED"
            m.record_version += 1
        transition_escrow_status(escrow, "IN_PROGRESS")
        order.status = "IN_PRODUCTION"

    elif outcome == "REFUND_UNRELEASED":
        refund_amt = refund_to_buyer_paise if refund_to_buyer_paise > 0 else rem
        if refund_amt > rem:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Refund amount ({refund_amt}) exceeds remaining escrow balance ({rem})",
            )
        new_bal = rem - refund_amt
        escrow.remaining_balance_paise = new_bal
        escrow.total_held_paise = new_bal
        escrow.total_refunded_paise += refund_amt
        escrow.status = "REFUNDED" if new_bal == 0 and escrow.total_released_artisan_paise == 0 else "PARTIALLY_REFUNDED"
        escrow.record_version += 1

        append_ledger_event(
            db,
            escrow=escrow,
            event_type="REFUND_ISSUED",
            actor_user_id=resolver.id,
            actor_role=resolver.role.name,
            amount_paise=refund_amt,
            previous_balance_paise=rem,
            new_balance_paise=new_bal,
            related_approval_id=app_req.id,
            payload={"dispute_id": dispute.id, "simulated": escrow.is_simulated},
        )
        for m in db.query(EscrowMilestone).filter(
            EscrowMilestone.escrow_account_id == escrow.id, EscrowMilestone.release_status == "UNRELEASED"
        ):
            m.status = "CANCELLED"
            m.record_version += 1

        order.status = "CANCELLED"
        for item in order.items:
            db.execute(
                update(ProductInventory)
                .where(ProductInventory.product_id == item.product_id, ProductInventory.reserved_stock >= item.quantity)
                .values(
                    available_stock=ProductInventory.available_stock + item.quantity,
                    reserved_stock=ProductInventory.reserved_stock - item.quantity,
                )
            )

    elif outcome == "PARTIAL_ALLOCATION":
        alloc_total = refund_to_buyer_paise + release_to_artisan_paise + commission_paise
        if alloc_total <= 0 or alloc_total > rem:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Total allocation ({alloc_total}) must be positive and <= remaining balance ({rem})",
            )
        cur_bal = rem
        if release_to_artisan_paise > 0:
            nxt = cur_bal - release_to_artisan_paise
            escrow.total_released_artisan_paise += release_to_artisan_paise
            escrow.released_paise += release_to_artisan_paise
            escrow.remaining_balance_paise = nxt
            escrow.total_held_paise = nxt
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="FINAL_PAYMENT_RELEASED",
                actor_user_id=resolver.id,
                actor_role=resolver.role.name,
                amount_paise=release_to_artisan_paise,
                previous_balance_paise=cur_bal,
                new_balance_paise=nxt,
                related_approval_id=app_req.id,
                payload={"dispute_id": dispute.id, "partial_allocation": True},
            )
            cur_bal = nxt
        if commission_paise > 0:
            nxt = cur_bal - commission_paise
            escrow.total_commission_released_paise += commission_paise
            escrow.remaining_balance_paise = nxt
            escrow.total_held_paise = nxt
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="COMMISSION_RELEASED",
                actor_user_id=resolver.id,
                actor_role=resolver.role.name,
                amount_paise=commission_paise,
                previous_balance_paise=cur_bal,
                new_balance_paise=nxt,
                related_approval_id=app_req.id,
                payload={"dispute_id": dispute.id, "partial_allocation": True},
            )
            cur_bal = nxt
        if refund_to_buyer_paise > 0:
            nxt = cur_bal - refund_to_buyer_paise
            escrow.total_refunded_paise += refund_to_buyer_paise
            escrow.remaining_balance_paise = nxt
            escrow.total_held_paise = nxt
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="REFUND_ISSUED",
                actor_user_id=resolver.id,
                actor_role=resolver.role.name,
                amount_paise=refund_to_buyer_paise,
                previous_balance_paise=cur_bal,
                new_balance_paise=nxt,
                related_approval_id=app_req.id,
                payload={"dispute_id": dispute.id, "partial_allocation": True},
            )
        escrow.status = "PARTIALLY_REFUNDED" if refund_to_buyer_paise > 0 else "COMPLETED"
        escrow.record_version += 1
        order.status = "COMPLETED" if escrow.remaining_balance_paise == 0 else "CANCELLED"
    else:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Unsupported outcome '{outcome}'")

    dispute.status = "CLOSED"
    dispute.assigned_reviewer_id = resolver.id
    dispute.resolution_outcome = outcome
    dispute.resolution_notes = notes.strip()
    dispute.approval_request_id = app_req.id
    dispute.resolved_at = utcnow()

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="DISPUTE_RESOLVED",
        actor_user_id=resolver.id,
        actor_role=resolver.role.name,
        amount_paise=0,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        related_approval_id=app_req.id,
        payload={"dispute_id": dispute.id, "outcome": outcome},
    )

    recon = reconcile_escrow_account(db, escrow)
    if not recon["is_balanced"]:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=recon["discrepancies"])

    db.commit()
    db.refresh(dispute)
    return dispute
