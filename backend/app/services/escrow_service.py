"""Simulated milestone-based escrow, evidence, approval integration, and atomic payment release."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.ai_approval import ApprovalRequest
from app.models.escrow import (
    EscrowAccount,
    EscrowMilestone,
    LocalNotification,
    MilestoneEvidence,
    OrderDelivery,
)
from app.models.marketplace import Order, OrderEvent, Product, ProductInventory
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.services.approval_engine import create_approval_request, decide_approval
from app.services.ledger_service import append_ledger_event, reconcile_escrow_account

DEFAULT_MILESTONE_SPEC = [
    {
        "milestone_name": "Yarn and raw materials",
        "milestone_type": "YARN_AND_RAW_MATERIALS",
        "percentage": 30,
        "required_evidence_type": "raw_material_photo",
    },
    {
        "milestone_name": "Weaving progress",
        "milestone_type": "WEAVING_PROGRESS",
        "percentage": 30,
        "required_evidence_type": "weaving_progress_photo",
    },
    {
        "milestone_name": "Final delivery",
        "milestone_type": "FINAL_DELIVERY",
        "percentage": 40,
        "required_evidence_type": "delivery_verification_photo",
    },
]

ESCROW_TRANSITIONS: dict[str, set[str]] = {
    "CREATED": {"AWAITING_FUNDING", "CANCELLED"},
    "AWAITING_FUNDING": {"FUNDED", "CANCELLED"},
    "FUNDED": {"IN_PROGRESS", "FROZEN", "DISPUTED", "REFUNDED", "CANCELLED"},
    "IN_PROGRESS": {"AWAITING_DELIVERY_VERIFICATION", "AWAITING_FINAL_APPROVAL", "FROZEN", "DISPUTED", "PARTIALLY_REFUNDED", "REFUNDED"},
    "AWAITING_DELIVERY_VERIFICATION": {"AWAITING_FINAL_APPROVAL", "FROZEN", "DISPUTED", "PARTIALLY_REFUNDED", "REFUNDED"},
    "AWAITING_FINAL_APPROVAL": {"COMPLETED", "FROZEN", "DISPUTED", "PARTIALLY_REFUNDED", "REFUNDED"},
    "FROZEN": {"IN_PROGRESS", "AWAITING_DELIVERY_VERIFICATION", "AWAITING_FINAL_APPROVAL", "DISPUTED", "PARTIALLY_REFUNDED", "REFUNDED", "COMPLETED"},
    "DISPUTED": {"IN_PROGRESS", "AWAITING_DELIVERY_VERIFICATION", "AWAITING_FINAL_APPROVAL", "PARTIALLY_REFUNDED", "REFUNDED", "COMPLETED"},
    "PARTIALLY_REFUNDED": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "REFUNDED": set(),
    "CANCELLED": set(),
}

ALLOWED_EVIDENCE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".txt"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def compute_milestone_amounts(entitlement_paise: int, specs: list[dict[str, object]]) -> list[int]:
    """Validate percentages sum to 100 and assign any deterministic rounding remainder to the final milestone."""
    if not specs:
        raise ValueError("Milestone configuration cannot be empty")
    total_pct = sum(int(s["percentage"]) for s in specs)
    if total_pct != 100:
        raise ValueError(f"Milestone percentages must sum to exactly 100 (got {total_pct})")
    if any(int(s["percentage"]) <= 0 for s in specs):
        raise ValueError("Each milestone percentage must be positive")

    amounts: list[int] = []
    running = 0
    for idx, spec in enumerate(specs):
        if idx == len(specs) - 1:
            amounts.append(entitlement_paise - running)
        else:
            amt = (entitlement_paise * int(spec["percentage"])) // 100
            amounts.append(amt)
            running += amt
    return amounts


def transition_escrow_status(escrow: EscrowAccount, target: str) -> None:
    allowed = ESCROW_TRANSITIONS.get(escrow.status, set())
    if target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid escrow status transition from '{escrow.status}' to '{target}'",
        )
    escrow.status = target
    escrow.record_version += 1


def create_escrow_for_order(
    db: Session,
    *,
    order: Order,
    actor_user: User,
    milestone_specs: list[dict[str, object]] | None = None,
) -> EscrowAccount:
    if order.status not in ("CONFIRMED", "AWAITING_ESCROW"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Escrow can only be created for confirmed orders (current status: '{order.status}')",
        )
    existing = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Escrow account already exists for this order")

    specs = milestone_specs or DEFAULT_MILESTONE_SPEC
    entitlement = order.total_amount_paise - order.commission_amount_paise
    try:
        amounts = compute_milestone_amounts(entitlement, specs)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    snapshot_json = json.dumps(specs, sort_keys=True)
    escrow = EscrowAccount(
        order_id=order.id,
        artisan_id=order.artisan_id,
        buyer_profile_id=order.buyer_profile_id,
        total_order_amount_paise=order.total_amount_paise,
        commission_rate_bps=order.commission_rate_bps,
        platform_commission_paise=order.commission_amount_paise,
        artisan_entitlement_paise=entitlement,
        total_funded_paise=0,
        total_held_paise=0,
        remaining_balance_paise=0,
        released_paise=0,
        total_released_artisan_paise=0,
        total_commission_released_paise=0,
        total_refunded_paise=0,
        currency="INR",
        status="CREATED",
        milestone_config_snapshot=snapshot_json,
        is_simulated=True,
        record_version=1,
    )
    db.add(escrow)
    db.flush()

    for idx, (spec, amt) in enumerate(zip(specs, amounts), start=1):
        db.add(
            EscrowMilestone(
                escrow_account_id=escrow.id,
                order_id=order.id,
                milestone_name=str(spec["milestone_name"]),
                milestone_type=str(spec["milestone_type"]),
                sequence_order=idx,
                percentage_allocation=int(spec["percentage"]),
                amount_paise=amt,
                required_evidence_type=str(spec["required_evidence_type"]),
                evidence_submission_status="NONE",
                verification_status="PENDING" if idx == len(specs) else "NOT_REQUIRED",
                release_status="UNRELEASED",
                status="LOCKED",
            )
        )

    transition_escrow_status(escrow, "AWAITING_FUNDING")
    if order.status == "CONFIRMED":
        order.status = "AWAITING_ESCROW"
        db.add(
            OrderEvent(
                order_id=order.id,
                actor_user_id=actor_user.id,
                from_status="CONFIRMED",
                to_status="AWAITING_ESCROW",
                note=f"Simulated escrow #{escrow.id} created; awaiting buyer funding.",
                is_simulated=order.is_simulated,
            )
        )

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="ESCROW_CREATED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=order.total_amount_paise,
        previous_balance_paise=0,
        new_balance_paise=0,
        payload={
            "order_code": order.order_code,
            "commission_rate_bps": escrow.commission_rate_bps,
            "artisan_entitlement_paise": entitlement,
            "simulated": escrow.is_simulated,
        },
    )
    db.commit()
    db.refresh(escrow)
    return escrow


def submit_milestone_for_review(
    db: Session,
    *,
    escrow: EscrowAccount,
    milestone: EscrowMilestone,
    actor_user: User,
    note: str = "",
) -> EscrowMilestone:
    """Explicitly move an active milestone with submitted evidence into UNDER_REVIEW."""
    if escrow.status in ("FROZEN", "DISPUTED", "CANCELLED", "REFUNDED", "COMPLETED", "AWAITING_FUNDING", "CREATED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit milestone while escrow is '{escrow.status}'",
        )
    if milestone.status not in ("AVAILABLE", "EVIDENCE_SUBMITTED", "REJECTED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone #{milestone.sequence_order} cannot be submitted from status '{milestone.status}'",
        )
    if milestone.evidence_submission_status not in ("SUBMITTED", "APPROVED"):
        if not note.strip():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Milestone evidence must be submitted (or provide an evidence note) before review submission",
            )
        ev = MilestoneEvidence(
            milestone_id=milestone.id,
            submitted_by_user_id=actor_user.id,
            evidence_type=milestone.required_evidence_type,
            file_path=None,
            file_hash=None,
            description=note.strip(),
            review_status="PENDING",
        )
        db.add(ev)
        milestone.evidence_submission_status = "SUBMITTED"
        milestone.evidence_ref = f"note:{note.strip()[:80]}"

    milestone.status = "UNDER_REVIEW"
    milestone.submitted_at = milestone.submitted_at or utcnow()
    milestone.record_version += 1

    if escrow.status == "FUNDED":
        transition_escrow_status(escrow, "IN_PROGRESS")

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="EVIDENCE_SUBMITTED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=0,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        related_milestone_id=milestone.id,
        payload={"milestone_name": milestone.milestone_name, "action": "submit_for_review", "note": note.strip()},
    )
    db.commit()
    db.refresh(milestone)
    return milestone


def refund_escrow_simulated(
    db: Session,
    *,
    escrow: EscrowAccount,
    actor_user: User,
    reason: str,
    refund_amount_paise: int | None = None,
) -> EscrowAccount:
    """Refund unreleased escrow funds back to simulated buyer account and reconcile invariants."""
    if actor_user.role.name != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only platform administrators may execute a direct escrow refund",
        )
    if escrow.status in ("COMPLETED", "REFUNDED", "CANCELLED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Escrow cannot be refunded in status '{escrow.status}'",
        )
    if escrow.remaining_balance_paise <= 0:
        # Unfunded escrow cancellation
        if escrow.status in ("CREATED", "AWAITING_FUNDING"):
            transition_escrow_status(escrow, "CANCELLED")
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="REFUND_ISSUED",
                actor_user_id=actor_user.id,
                actor_role=actor_user.role.name,
                amount_paise=0,
                previous_balance_paise=0,
                new_balance_paise=0,
                payload={"reason": reason.strip(), "note": "Unfunded escrow cancelled"},
            )
            db.commit()
            db.refresh(escrow)
            return escrow
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No remaining balance available to refund")

    amt = escrow.remaining_balance_paise if refund_amount_paise is None else int(refund_amount_paise)
    if amt <= 0 or amt > escrow.remaining_balance_paise:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Refund amount must be between 1 and {escrow.remaining_balance_paise} paise",
        )

    prev_bal = escrow.remaining_balance_paise
    new_bal = prev_bal - amt
    escrow.remaining_balance_paise = new_bal
    escrow.total_held_paise = new_bal
    escrow.total_refunded_paise += amt

    target_status = (
        "REFUNDED"
        if (new_bal == 0 and escrow.total_released_artisan_paise == 0 and escrow.total_commission_released_paise == 0)
        else "PARTIALLY_REFUNDED"
    )
    transition_escrow_status(escrow, target_status)

    for m in escrow.milestones:
        if m.release_status == "UNRELEASED" and new_bal == 0:
            m.status = "CANCELLED"
            m.decision_reason = reason.strip()

    order = db.get(Order, escrow.order_id)
    if order is not None and order.status not in ("COMPLETED", "CANCELLED"):
        prev_ord = order.status
        order.status = "CANCELLED"
        for item in order.items:
            db.execute(
                update(ProductInventory)
                .where(
                    ProductInventory.product_id == item.product_id,
                    ProductInventory.reserved_stock >= item.quantity,
                )
                .values(
                    reserved_stock=ProductInventory.reserved_stock - item.quantity,
                    available_stock=ProductInventory.available_stock + item.quantity,
                )
            )
        db.add(
            OrderEvent(
                order_id=order.id,
                actor_user_id=actor_user.id,
                from_status=prev_ord,
                to_status="CANCELLED",
                note=f"Simulated escrow refund issued ({amt} paise): {reason.strip()}",
                is_simulated=order.is_simulated,
            )
        )

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="REFUND_ISSUED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=amt,
        previous_balance_paise=prev_bal,
        new_balance_paise=new_bal,
        payload={"reason": reason.strip(), "simulated": escrow.is_simulated},
    )

    recon = reconcile_escrow_account(db, escrow)
    if not recon["is_balanced"]:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=recon["discrepancies"])

    db.commit()
    db.refresh(escrow)
    return escrow


def fund_escrow_simulated(
    db: Session,
    *,
    escrow: EscrowAccount,
    actor_user: User,
    expected_amount_paise: int,
    buyer_confirmed: bool,
    idempotency_key: str,
) -> EscrowAccount:
    if not buyer_confirmed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Explicit authenticated buyer confirmation is required for simulated funding",
        )
    if expected_amount_paise <= 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Funding amount must be positive")
    if expected_amount_paise != escrow.total_order_amount_paise:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Funding amount ({expected_amount_paise}) must equal exact order total ({escrow.total_order_amount_paise})",
        )

    # Authorization: only the real buyer, or admin for simulated buyer (never the artisan!)
    bp = db.get(BuyerProfile, escrow.buyer_profile_id)
    if actor_user.role.name != "admin":
        if bp is None or bp.is_simulated or bp.user_id != actor_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the order's authenticated buyer (or admin for simulated buyers) may fund escrow",
            )

    if escrow.funding_idempotency_key == idempotency_key and escrow.status in ("FUNDED", "IN_PROGRESS", "COMPLETED"):
        return escrow

    if escrow.status != "AWAITING_FUNDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Escrow cannot be funded in status '{escrow.status}'",
        )

    dup_key = (
        db.query(EscrowAccount)
        .filter(EscrowAccount.funding_idempotency_key == idempotency_key, EscrowAccount.id != escrow.id)
        .first()
    )
    if dup_key is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate funding idempotency key")

    order = db.get(Order, escrow.order_id)
    if order is None or order.status not in ("CONFIRMED", "AWAITING_ESCROW"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order status does not permit funding")

    res = db.execute(
        update(EscrowAccount)
        .where(
            EscrowAccount.id == escrow.id,
            EscrowAccount.status == "AWAITING_FUNDING",
            EscrowAccount.record_version == escrow.record_version,
        )
        .values(
            total_funded_paise=expected_amount_paise,
            total_held_paise=expected_amount_paise,
            remaining_balance_paise=expected_amount_paise,
            status="FUNDED",
            funding_idempotency_key=idempotency_key,
            funded_at=utcnow(),
            record_version=escrow.record_version + 1,
        )
    )
    if res.rowcount != 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Concurrent funding conflict detected")

    db.expire(escrow)
    db.refresh(escrow)

    # Unlock Milestone 1
    m1 = (
        db.query(EscrowMilestone)
        .filter(EscrowMilestone.escrow_account_id == escrow.id, EscrowMilestone.sequence_order == 1)
        .first()
    )
    if m1 and m1.status == "LOCKED":
        m1.status = "AVAILABLE"

    prev_ord_status = order.status
    order.status = "IN_PRODUCTION"
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=actor_user.id,
            from_status=prev_ord_status,
            to_status="IN_PRODUCTION",
            note=f"Simulated escrow funded ({expected_amount_paise} paise). Milestone 1 unlocked.",
            is_simulated=escrow.is_simulated,
        )
    )

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="ESCROW_FUNDED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=expected_amount_paise,
        previous_balance_paise=0,
        new_balance_paise=expected_amount_paise,
        idempotency_key=idempotency_key,
        payload={"simulated": True, "buyer_confirmed": True},
    )

    recon = reconcile_escrow_account(db, escrow)
    if not recon["is_balanced"]:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=recon["discrepancies"])

    db.commit()
    db.refresh(escrow)
    return escrow


def submit_milestone_for_review(
    db: Session,
    *,
    escrow: EscrowAccount,
    milestone: EscrowMilestone,
    actor_user: User,
    note: str = "",
) -> EscrowMilestone:
    """Explicitly move an active milestone with submitted evidence into UNDER_REVIEW."""
    if escrow.status in ("FROZEN", "DISPUTED", "CANCELLED", "REFUNDED", "COMPLETED", "AWAITING_FUNDING", "CREATED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit milestone while escrow is '{escrow.status}'",
        )
    if milestone.status not in ("AVAILABLE", "EVIDENCE_SUBMITTED", "REJECTED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone #{milestone.sequence_order} cannot be submitted from status '{milestone.status}'",
        )
    if milestone.evidence_submission_status not in ("SUBMITTED", "APPROVED"):
        if not note.strip():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Milestone evidence must be submitted (or provide an evidence note) before review submission",
            )
        ev = MilestoneEvidence(
            milestone_id=milestone.id,
            submitted_by_user_id=actor_user.id,
            evidence_type=milestone.required_evidence_type,
            file_path=None,
            file_hash=None,
            description=note.strip(),
            review_status="PENDING",
        )
        db.add(ev)
        milestone.evidence_submission_status = "SUBMITTED"
        milestone.evidence_ref = f"note:{note.strip()[:80]}"

    milestone.status = "UNDER_REVIEW"
    milestone.submitted_at = milestone.submitted_at or utcnow()
    milestone.record_version += 1

    if escrow.status == "FUNDED":
        transition_escrow_status(escrow, "IN_PROGRESS")

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="EVIDENCE_SUBMITTED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=0,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        related_milestone_id=milestone.id,
        payload={"milestone_name": milestone.milestone_name, "action": "submit_for_review", "note": note.strip()},
    )
    db.commit()
    db.refresh(milestone)
    return milestone


def refund_escrow_simulated(
    db: Session,
    *,
    escrow: EscrowAccount,
    actor_user: User,
    reason: str,
    refund_amount_paise: int | None = None,
) -> EscrowAccount:
    """Refund unreleased escrow funds back to simulated buyer account and reconcile invariants."""
    if actor_user.role.name != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only platform administrators may execute a direct escrow refund",
        )
    if escrow.status in ("COMPLETED", "REFUNDED", "CANCELLED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Escrow cannot be refunded in status '{escrow.status}'",
        )
    if escrow.remaining_balance_paise <= 0:
        # Unfunded escrow cancellation
        if escrow.status in ("CREATED", "AWAITING_FUNDING"):
            transition_escrow_status(escrow, "CANCELLED")
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="REFUND_ISSUED",
                actor_user_id=actor_user.id,
                actor_role=actor_user.role.name,
                amount_paise=0,
                previous_balance_paise=0,
                new_balance_paise=0,
                payload={"reason": reason.strip(), "note": "Unfunded escrow cancelled"},
            )
            db.commit()
            db.refresh(escrow)
            return escrow
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No remaining balance available to refund")

    amt = escrow.remaining_balance_paise if refund_amount_paise is None else int(refund_amount_paise)
    if amt <= 0 or amt > escrow.remaining_balance_paise:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Refund amount must be between 1 and {escrow.remaining_balance_paise} paise",
        )

    prev_bal = escrow.remaining_balance_paise
    new_bal = prev_bal - amt
    escrow.remaining_balance_paise = new_bal
    escrow.total_held_paise = new_bal
    escrow.total_refunded_paise += amt

    target_status = (
        "REFUNDED"
        if (new_bal == 0 and escrow.total_released_artisan_paise == 0 and escrow.total_commission_released_paise == 0)
        else "PARTIALLY_REFUNDED"
    )
    transition_escrow_status(escrow, target_status)

    for m in escrow.milestones:
        if m.release_status == "UNRELEASED" and new_bal == 0:
            m.status = "CANCELLED"
            m.decision_reason = reason.strip()

    order = db.get(Order, escrow.order_id)
    if order is not None and order.status not in ("COMPLETED", "CANCELLED"):
        prev_ord = order.status
        order.status = "CANCELLED"
        for item in order.items:
            db.execute(
                update(ProductInventory)
                .where(
                    ProductInventory.product_id == item.product_id,
                    ProductInventory.reserved_stock >= item.quantity,
                )
                .values(
                    reserved_stock=ProductInventory.reserved_stock - item.quantity,
                    available_stock=ProductInventory.available_stock + item.quantity,
                )
            )
        db.add(
            OrderEvent(
                order_id=order.id,
                actor_user_id=actor_user.id,
                from_status=prev_ord,
                to_status="CANCELLED",
                note=f"Simulated escrow refund issued ({amt} paise): {reason.strip()}",
                is_simulated=order.is_simulated,
            )
        )

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="REFUND_ISSUED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=amt,
        previous_balance_paise=prev_bal,
        new_balance_paise=new_bal,
        payload={"reason": reason.strip(), "simulated": escrow.is_simulated},
    )

    recon = reconcile_escrow_account(db, escrow)
    if not recon["is_balanced"]:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=recon["discrepancies"])

    db.commit()
    db.refresh(escrow)
    return escrow


async def save_milestone_evidence(
    db: Session,
    *,
    escrow: EscrowAccount,
    milestone: EscrowMilestone,
    actor_user: User,
    evidence_type: str,
    description: str,
    upload: UploadFile | None,
    evidence_dir: Path,
    max_bytes: int,
) -> MilestoneEvidence:
    if escrow.status in ("FROZEN", "DISPUTED", "CANCELLED", "REFUNDED", "COMPLETED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit evidence while escrow is '{escrow.status}'",
        )
    if milestone.status in ("LOCKED", "RELEASED", "FROZEN", "CANCELLED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone #{milestone.sequence_order} is '{milestone.status}' and cannot accept evidence",
        )

    rel_path: str | None = None
    file_hash: str | None = None
    if upload is not None and upload.filename:
        raw_name = Path(upload.filename).name
        ext = Path(raw_name).suffix.lower()
        if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported evidence extension '{ext}'",
            )
        payload = await upload.read(max_bytes + 1)
        if not payload or len(payload) > max_bytes:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Evidence file empty or exceeds limit")
        if ext in {".jpg", ".jpeg", ".png", ".webp"}:
            import io

            try:
                with Image.open(io.BytesIO(payload)) as im:
                    im.verify()
            except (UnidentifiedImageError, OSError) as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid evidence image") from exc

        file_hash = hashlib.sha256(payload).hexdigest()
        target_dir = (evidence_dir / str(escrow.id)).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"ev_m{milestone.sequence_order}_{uuid.uuid4().hex[:12]}{ext}"
        dest = (target_dir / safe_name).resolve()
        dest.write_bytes(payload)
        rel_path = f"escrow_evidence/{escrow.id}/{safe_name}"

    ev = MilestoneEvidence(
        milestone_id=milestone.id,
        submitted_by_user_id=actor_user.id,
        evidence_type=evidence_type.strip(),
        file_path=rel_path,
        file_hash=file_hash,
        description=description.strip(),
        review_status="PENDING",
    )
    db.add(ev)
    milestone.evidence_submission_status = "SUBMITTED"
    milestone.evidence_ref = rel_path or f"note:{description[:80]}"
    milestone.status = "EVIDENCE_SUBMITTED"
    milestone.submitted_at = utcnow()
    milestone.record_version += 1

    if escrow.status == "FUNDED":
        transition_escrow_status(escrow, "IN_PROGRESS")

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="EVIDENCE_SUBMITTED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=0,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        related_milestone_id=milestone.id,
        payload={
            "evidence_type": evidence_type,
            "file_hash": file_hash,
            "disclaimer": "Uploaded evidence does not independently prove physical manufacturing.",
        },
    )
    db.commit()
    db.refresh(ev)
    return ev


def review_milestone_evidence(
    db: Session,
    *,
    escrow: EscrowAccount,
    milestone: EscrowMilestone,
    reviewer: User,
    approved: bool,
    comments: str,
) -> EscrowMilestone:
    if milestone.evidence_submission_status != "SUBMITTED" and milestone.status not in (
        "EVIDENCE_SUBMITTED",
        "UNDER_REVIEW",
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No submitted evidence awaiting review")

    latest_ev = (
        db.query(MilestoneEvidence)
        .filter(MilestoneEvidence.milestone_id == milestone.id)
        .order_by(MilestoneEvidence.id.desc())
        .first()
    )
    if latest_ev:
        latest_ev.review_status = "APPROVED" if approved else "REJECTED"
        latest_ev.reviewer_id = reviewer.id
        latest_ev.reviewed_at = utcnow()
        latest_ev.review_comments = comments.strip()

    if approved:
        milestone.evidence_submission_status = "APPROVED"
        milestone.status = "UNDER_REVIEW"
    else:
        milestone.evidence_submission_status = "REJECTED"
        milestone.status = "REJECTED"
        milestone.decision_reason = comments.strip()
    milestone.record_version += 1

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="EVIDENCE_REVIEWED",
        actor_user_id=reviewer.id,
        actor_role=reviewer.role.name,
        amount_paise=0,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        related_milestone_id=milestone.id,
        payload={"approved": approved, "comments": comments.strip()},
    )
    db.commit()
    db.refresh(milestone)
    return milestone


def _resolve_milestone_approving_user_id(
    db: Session,
    *,
    escrow: EscrowAccount,
    artisan_user_id: int,
    designated_buyer_reviewer_user_id: int | None = None,
) -> int:
    bp = db.get(BuyerProfile, escrow.buyer_profile_id)
    if bp is not None and not bp.is_simulated and bp.user_id is not None:
        return bp.user_id
    # For simulated buyers (WB001-WB030), an artisan MUST NEVER approve their own payout.
    if designated_buyer_reviewer_user_id is not None and designated_buyer_reviewer_user_id != artisan_user_id:
        return designated_buyer_reviewer_user_id
    admin_user = (
        db.query(User)
        .filter(User.id != artisan_user_id)
        .join(User.role)
        .filter_by(name="admin")
        .first()
    )
    if admin_user is not None:
        return admin_user.id
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="A non-artisan buyer or admin reviewer account is required to approve buyer-controlled milestone payouts",
    )


def request_milestone_release_approval(
    db: Session,
    *,
    escrow: EscrowAccount,
    milestone: EscrowMilestone,
    requesting_user: User,
    designated_approver_user_id: int | None = None,
    expires_hours: int = 24,
) -> ApprovalRequest:
    if escrow.status in ("FROZEN", "DISPUTED", "CANCELLED", "REFUNDED", "COMPLETED", "AWAITING_FUNDING", "CREATED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot request milestone approval while escrow is '{escrow.status}'",
        )
    if milestone.release_status == "RELEASED" or milestone.status == "RELEASED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Milestone is already released")
    if milestone.sequence_order > 1:
        prev = (
            db.query(EscrowMilestone)
            .filter(
                EscrowMilestone.escrow_account_id == escrow.id,
                EscrowMilestone.sequence_order < milestone.sequence_order,
            )
            .all()
        )
        if any(p.release_status != "RELEASED" for p in prev):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Previous milestones must be released sequentially first",
            )
    if milestone.evidence_submission_status not in ("SUBMITTED", "APPROVED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Required milestone evidence must be submitted before requesting payout approval",
        )

    # Final milestone requires delivery confirmation & verification clearance
    delivery_ver_id = None
    if milestone.milestone_type == "FINAL_DELIVERY":
        delivery = db.query(OrderDelivery).filter(OrderDelivery.order_id == escrow.order_id).first()
        if delivery is None or not delivery.receipt_confirmed or not delivery.delivery_accepted:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Buyer receipt confirmation and delivery acceptance are required before final payment approval",
            )
        ver_ok = delivery.verification_status == "MATCH" or delivery.manual_review_outcome == "APPROVED_MANUAL_REVIEW"
        if not ver_ok:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Fabric verification status '{delivery.verification_status}' blocks final payment without manual review",
            )
        delivery_ver_id = delivery.latest_verification_id

    art = db.get(ArtisanProfile, escrow.artisan_id)
    artisan_user_id = art.user_id if art else -1
    approving_user_id = _resolve_milestone_approving_user_id(
        db,
        escrow=escrow,
        artisan_user_id=artisan_user_id,
        designated_buyer_reviewer_user_id=designated_approver_user_id,
    )

    action_name = (
        "payment_release"
        if milestone.milestone_type != "FINAL_DELIVERY"
        else "final_delivery_payment_release"
    )
    order = db.get(Order, escrow.order_id)
    item_prod_id = order.items[0].product_id if (order and order.items) else None
    item_qty = order.items[0].quantity if (order and order.items) else 1

    req = create_approval_request(
        db,
        requesting_user_id=requesting_user.id,
        approving_user_id=approving_user_id,
        proposed_action=action_name,
        product_id=item_prod_id,
        buyer_profile_id=escrow.buyer_profile_id,
        quantity=item_qty,
        unit_price_paise=milestone.amount_paise,
        total_value_paise=milestone.amount_paise,
        conditions=(
            f"escrow_id={escrow.id};milestone_id={milestone.id};"
            f"seq={milestone.sequence_order};verification_id={delivery_ver_id};simulated={escrow.is_simulated}"
        ),
        summary=f"Approve release of Milestone {milestone.sequence_order} ({milestone.milestone_name}) INR {milestone.amount_paise/100:.2f}",
        expires_hours=expires_hours,
    )
    req.escrow_id = escrow.id
    req.milestone_id = milestone.id

    milestone.approval_request_id = req.id
    milestone.status = "PENDING_APPROVAL"
    milestone.record_version += 1

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="MILESTONE_APPROVAL_REQUESTED",
        actor_user_id=requesting_user.id,
        actor_role=requesting_user.role.name,
        amount_paise=milestone.amount_paise,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        related_approval_id=req.id,
        related_milestone_id=milestone.id,
        payload={"milestone_name": milestone.milestone_name, "approving_user_id": approving_user_id},
    )
    db.commit()
    db.refresh(req)
    return req


def execute_milestone_release(
    db: Session,
    *,
    escrow: EscrowAccount,
    milestone: EscrowMilestone,
    acting_user: User,
    idempotency_key: str,
) -> EscrowAccount:
    """Atomically execute a milestone payout after validating approval, sequence, balances, and invariants."""
    if milestone.release_idempotency_key == idempotency_key and milestone.release_status == "RELEASED":
        return escrow

    if escrow.status in ("FROZEN", "DISPUTED", "CANCELLED", "REFUNDED", "COMPLETED", "AWAITING_FUNDING", "CREATED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot release payment while escrow is '{escrow.status}'",
        )
    if milestone.release_status == "RELEASED" or milestone.status == "RELEASED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Milestone has already been released")
    if milestone.approval_request_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Milestone requires an approval request first")

    app_req = db.get(ApprovalRequest, milestone.approval_request_id)
    if app_req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated approval request not found")

    if app_req.status != "EXECUTED":
        # Buyer/Admin must explicitly approve (either beforehand via /api/approvals/{id}/approve or as approving user)
        if acting_user.id != app_req.approving_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the authorized buyer/admin approver may approve and release this milestone payment",
            )
        decide_approval(
            db,
            approval_id=app_req.id,
            acting_user_id=acting_user.id,
            decision="APPROVED",
            reason="Approved for milestone payout release",
            idempotency_key=f"app-{idempotency_key}",
        )

    # Refresh and validate sequential & balance constraints
    db.refresh(escrow)
    db.refresh(milestone)
    if milestone.sequence_order > 1:
        prev = (
            db.query(EscrowMilestone)
            .filter(
                EscrowMilestone.escrow_account_id == escrow.id,
                EscrowMilestone.sequence_order < milestone.sequence_order,
            )
            .all()
        )
        if any(p.release_status != "RELEASED" for p in prev):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Previous milestone not released")

    amt = milestone.amount_paise
    if escrow.remaining_balance_paise < amt:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insufficient remaining escrow balance")

    # Atomic conditional updates prevent concurrent double-release
    m_res = db.execute(
        update(EscrowMilestone)
        .where(
            EscrowMilestone.id == milestone.id,
            EscrowMilestone.release_status == "UNRELEASED",
            EscrowMilestone.record_version == milestone.record_version,
        )
        .values(
            release_status="RELEASED",
            status="RELEASED",
            approved_at=milestone.approved_at or utcnow(),
            completed_at=utcnow(),
            release_idempotency_key=idempotency_key,
            record_version=milestone.record_version + 1,
        )
    )
    if m_res.rowcount != 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Concurrent milestone release conflict")

    prev_bal = escrow.remaining_balance_paise
    new_bal = prev_bal - amt
    e_res = db.execute(
        update(EscrowAccount)
        .where(
            EscrowAccount.id == escrow.id,
            EscrowAccount.remaining_balance_paise >= amt,
            EscrowAccount.record_version == escrow.record_version,
        )
        .values(
            remaining_balance_paise=new_bal,
            total_held_paise=new_bal,
            total_released_artisan_paise=EscrowAccount.total_released_artisan_paise + amt,
            released_paise=EscrowAccount.released_paise + amt,
            record_version=escrow.record_version + 1,
        )
    )
    if e_res.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Concurrent escrow balance update conflict")

    db.expire(escrow)
    db.refresh(escrow)

    ev_type_map = {
        "YARN_AND_RAW_MATERIALS": "YARN_PAYMENT_RELEASED",
        "WEAVING_PROGRESS": "PROGRESS_PAYMENT_RELEASED",
        "FINAL_DELIVERY": "FINAL_PAYMENT_RELEASED",
    }
    append_ledger_event(
        db,
        escrow=escrow,
        event_type=ev_type_map.get(milestone.milestone_type, "PROGRESS_PAYMENT_RELEASED"),
        actor_user_id=acting_user.id,
        actor_role=acting_user.role.name,
        amount_paise=amt,
        previous_balance_paise=prev_bal,
        new_balance_paise=new_bal,
        related_approval_id=app_req.id,
        related_milestone_id=milestone.id,
        idempotency_key=idempotency_key,
        payload={"milestone_name": milestone.milestone_name, "simulated": escrow.is_simulated},
    )

    # Unlock next milestone or complete escrow & release platform commission
    next_m = (
        db.query(EscrowMilestone)
        .filter(
            EscrowMilestone.escrow_account_id == escrow.id,
            EscrowMilestone.sequence_order == milestone.sequence_order + 1,
        )
        .first()
    )
    if next_m is not None and next_m.status == "LOCKED":
        next_m.status = "AVAILABLE"
    elif next_m is None:
        # Final milestone released -> release platform commission and mark COMPLETED
        comm = escrow.platform_commission_paise
        if comm > 0:
            if escrow.remaining_balance_paise < comm:
                db.rollback()
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insufficient balance for commission release")
            c_prev = escrow.remaining_balance_paise
            c_new = c_prev - comm
            escrow.remaining_balance_paise = c_new
            escrow.total_held_paise = c_new
            escrow.total_commission_released_paise += comm
            escrow.record_version += 1
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="COMMISSION_RELEASED",
                actor_user_id=acting_user.id,
                actor_role=acting_user.role.name,
                amount_paise=comm,
                previous_balance_paise=c_prev,
                new_balance_paise=c_new,
                related_approval_id=app_req.id,
                payload={"commission_rate_bps": escrow.commission_rate_bps, "simulated": escrow.is_simulated},
            )

        escrow.status = "COMPLETED"
        escrow.completed_at = utcnow()
        escrow.record_version += 1
        append_ledger_event(
            db,
            escrow=escrow,
            event_type="ESCROW_COMPLETED",
            actor_user_id=acting_user.id,
            actor_role=acting_user.role.name,
            amount_paise=0,
            previous_balance_paise=escrow.remaining_balance_paise,
            new_balance_paise=escrow.remaining_balance_paise,
            payload={"order_id": escrow.order_id, "simulated": escrow.is_simulated},
        )

        order = db.get(Order, escrow.order_id)
        if order is not None:
            prev_ord = order.status
            order.status = "COMPLETED"
            for item in order.items:
                db.execute(
                    update(ProductInventory)
                    .where(
                        ProductInventory.product_id == item.product_id,
                        ProductInventory.reserved_stock >= item.quantity,
                    )
                    .values(
                        reserved_stock=ProductInventory.reserved_stock - item.quantity,
                        sold_stock=ProductInventory.sold_stock + item.quantity,
                    )
                )
            db.add(
                OrderEvent(
                    order_id=order.id,
                    actor_user_id=acting_user.id,
                    from_status=prev_ord,
                    to_status="COMPLETED",
                    note="Final milestone and platform commission released; order completed.",
                    is_simulated=order.is_simulated,
                )
            )

    recon = reconcile_escrow_account(db, escrow)
    if not recon["is_balanced"]:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=recon["discrepancies"])

    db.commit()
    db.refresh(escrow)
    return escrow


def submit_milestone_for_review(
    db: Session,
    *,
    escrow: EscrowAccount,
    milestone: EscrowMilestone,
    actor_user: User,
    note: str = "",
) -> EscrowMilestone:
    """Explicitly move an active milestone with submitted evidence into UNDER_REVIEW."""
    if escrow.status in ("FROZEN", "DISPUTED", "CANCELLED", "REFUNDED", "COMPLETED", "AWAITING_FUNDING", "CREATED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit milestone while escrow is '{escrow.status}'",
        )
    if milestone.status not in ("AVAILABLE", "EVIDENCE_SUBMITTED", "REJECTED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone #{milestone.sequence_order} cannot be submitted from status '{milestone.status}'",
        )
    if milestone.evidence_submission_status not in ("SUBMITTED", "APPROVED"):
        if not note.strip():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Milestone evidence must be submitted (or provide an evidence note) before review submission",
            )
        ev = MilestoneEvidence(
            milestone_id=milestone.id,
            submitted_by_user_id=actor_user.id,
            evidence_type=milestone.required_evidence_type,
            file_path=None,
            file_hash=None,
            description=note.strip(),
            review_status="PENDING",
        )
        db.add(ev)
        milestone.evidence_submission_status = "SUBMITTED"
        milestone.evidence_ref = f"note:{note.strip()[:80]}"

    milestone.status = "UNDER_REVIEW"
    milestone.submitted_at = milestone.submitted_at or utcnow()
    milestone.record_version += 1

    if escrow.status == "FUNDED":
        transition_escrow_status(escrow, "IN_PROGRESS")

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="EVIDENCE_SUBMITTED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=0,
        previous_balance_paise=escrow.remaining_balance_paise,
        new_balance_paise=escrow.remaining_balance_paise,
        related_milestone_id=milestone.id,
        payload={"milestone_name": milestone.milestone_name, "action": "submit_for_review", "note": note.strip()},
    )
    db.commit()
    db.refresh(milestone)
    return milestone


def refund_escrow_simulated(
    db: Session,
    *,
    escrow: EscrowAccount,
    actor_user: User,
    reason: str,
    refund_amount_paise: int | None = None,
) -> EscrowAccount:
    """Refund unreleased escrow funds back to simulated buyer account and reconcile invariants."""
    if actor_user.role.name != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only platform administrators may execute a direct escrow refund",
        )
    if escrow.status in ("COMPLETED", "REFUNDED", "CANCELLED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Escrow cannot be refunded in status '{escrow.status}'",
        )
    if escrow.remaining_balance_paise <= 0:
        # Unfunded escrow cancellation
        if escrow.status in ("CREATED", "AWAITING_FUNDING"):
            transition_escrow_status(escrow, "CANCELLED")
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="REFUND_ISSUED",
                actor_user_id=actor_user.id,
                actor_role=actor_user.role.name,
                amount_paise=0,
                previous_balance_paise=0,
                new_balance_paise=0,
                payload={"reason": reason.strip(), "note": "Unfunded escrow cancelled"},
            )
            db.commit()
            db.refresh(escrow)
            return escrow
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No remaining balance available to refund")

    amt = escrow.remaining_balance_paise if refund_amount_paise is None else int(refund_amount_paise)
    if amt <= 0 or amt > escrow.remaining_balance_paise:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Refund amount must be between 1 and {escrow.remaining_balance_paise} paise",
        )

    prev_bal = escrow.remaining_balance_paise
    new_bal = prev_bal - amt
    escrow.remaining_balance_paise = new_bal
    escrow.total_held_paise = new_bal
    escrow.total_refunded_paise += amt

    target_status = (
        "REFUNDED"
        if (new_bal == 0 and escrow.total_released_artisan_paise == 0 and escrow.total_commission_released_paise == 0)
        else "PARTIALLY_REFUNDED"
    )
    transition_escrow_status(escrow, target_status)

    for m in escrow.milestones:
        if m.release_status == "UNRELEASED" and new_bal == 0:
            m.status = "CANCELLED"
            m.decision_reason = reason.strip()

    order = db.get(Order, escrow.order_id)
    if order is not None and order.status not in ("COMPLETED", "CANCELLED"):
        prev_ord = order.status
        order.status = "CANCELLED"
        for item in order.items:
            db.execute(
                update(ProductInventory)
                .where(
                    ProductInventory.product_id == item.product_id,
                    ProductInventory.reserved_stock >= item.quantity,
                )
                .values(
                    reserved_stock=ProductInventory.reserved_stock - item.quantity,
                    available_stock=ProductInventory.available_stock + item.quantity,
                )
            )
        db.add(
            OrderEvent(
                order_id=order.id,
                actor_user_id=actor_user.id,
                from_status=prev_ord,
                to_status="CANCELLED",
                note=f"Simulated escrow refund issued ({amt} paise): {reason.strip()}",
                is_simulated=order.is_simulated,
            )
        )

    append_ledger_event(
        db,
        escrow=escrow,
        event_type="REFUND_ISSUED",
        actor_user_id=actor_user.id,
        actor_role=actor_user.role.name,
        amount_paise=amt,
        previous_balance_paise=prev_bal,
        new_balance_paise=new_bal,
        payload={"reason": reason.strip(), "simulated": escrow.is_simulated},
    )

    recon = reconcile_escrow_account(db, escrow)
    if not recon["is_balanced"]:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=recon["discrepancies"])

    db.commit()
    db.refresh(escrow)
    return escrow
