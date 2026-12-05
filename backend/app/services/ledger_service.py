"""Append-only SHA-256 hash-chained transaction ledger and accounting reconciliation service."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.escrow import EscrowAccount, EscrowMilestone, TransactionEvent


def canonical_event_hash(
    *,
    escrow_account_id: int,
    order_id: int | None,
    event_sequence: int,
    event_type: str,
    actor_user_id: int | None,
    actor_role: str,
    amount_paise: int,
    currency: str,
    previous_balance_paise: int,
    new_balance_paise: int,
    related_approval_id: int | None,
    related_milestone_id: int | None,
    payload_summary: str,
    previous_event_hash: str,
) -> str:
    body = {
        "escrow_account_id": escrow_account_id,
        "order_id": order_id,
        "event_sequence": event_sequence,
        "event_type": event_type,
        "actor_user_id": actor_user_id,
        "actor_role": actor_role,
        "amount_paise": amount_paise,
        "currency": currency,
        "previous_balance_paise": previous_balance_paise,
        "new_balance_paise": new_balance_paise,
        "related_approval_id": related_approval_id,
        "related_milestone_id": related_milestone_id,
        "payload_summary": payload_summary,
        "previous_event_hash": previous_event_hash,
    }
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def append_ledger_event(
    db: Session,
    *,
    escrow: EscrowAccount,
    event_type: str,
    actor_user_id: int | None,
    actor_role: str,
    amount_paise: int,
    previous_balance_paise: int,
    new_balance_paise: int,
    payload: dict[str, Any],
    related_approval_id: int | None = None,
    related_milestone_id: int | None = None,
    idempotency_key: str | None = None,
) -> TransactionEvent:
    last = (
        db.query(TransactionEvent)
        .filter(TransactionEvent.escrow_account_id == escrow.id)
        .order_by(TransactionEvent.event_sequence.desc(), TransactionEvent.id.desc())
        .first()
    )
    seq = (last.event_sequence + 1) if last else 1
    prev_hash = last.current_event_hash if last else ("0" * 64)
    payload_str = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    cur_hash = canonical_event_hash(
        escrow_account_id=escrow.id,
        order_id=escrow.order_id,
        event_sequence=seq,
        event_type=event_type,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        amount_paise=amount_paise,
        currency=escrow.currency,
        previous_balance_paise=previous_balance_paise,
        new_balance_paise=new_balance_paise,
        related_approval_id=related_approval_id,
        related_milestone_id=related_milestone_id,
        payload_summary=payload_str,
        previous_event_hash=prev_hash,
    )

    ev = TransactionEvent(
        escrow_account_id=escrow.id,
        order_id=escrow.order_id,
        event_sequence=seq,
        event_type=event_type,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        amount_paise=amount_paise,
        currency=escrow.currency,
        previous_balance_paise=previous_balance_paise,
        new_balance_paise=new_balance_paise,
        related_approval_id=related_approval_id,
        related_milestone_id=related_milestone_id,
        idempotency_key=idempotency_key,
        is_simulated=escrow.is_simulated,
        payload_summary=payload_str,
        previous_event_hash=prev_hash,
        current_event_hash=cur_hash,
    )
    db.add(ev)
    db.flush()
    return ev


def verify_events_chain(events: list[TransactionEvent]) -> dict[str, Any]:
    """Verify SHA-256 hash chain, sequence monotonicity, and balance continuity."""
    mismatches: list[dict[str, Any]] = []
    expected_prev_hash = "0" * 64
    expected_seq = 1
    prev_bal: int | None = None

    for ev in events:
        if ev.event_sequence != expected_seq:
            mismatches.append(
                {
                    "event_id": ev.id,
                    "issue": f"sequence_mismatch: expected {expected_seq}, got {ev.event_sequence}",
                }
            )
        if ev.previous_event_hash != expected_prev_hash:
            mismatches.append(
                {
                    "event_id": ev.id,
                    "issue": "previous_event_hash_mismatch",
                }
            )
        if prev_bal is not None and ev.previous_balance_paise != prev_bal:
            mismatches.append(
                {
                    "event_id": ev.id,
                    "issue": f"balance_continuity_mismatch: expected {prev_bal}, got {ev.previous_balance_paise}",
                }
            )

        recomputed = canonical_event_hash(
            escrow_account_id=ev.escrow_account_id,
            order_id=ev.order_id,
            event_sequence=ev.event_sequence,
            event_type=ev.event_type,
            actor_user_id=ev.actor_user_id,
            actor_role=ev.actor_role,
            amount_paise=ev.amount_paise,
            currency=ev.currency,
            previous_balance_paise=ev.previous_balance_paise,
            new_balance_paise=ev.new_balance_paise,
            related_approval_id=ev.related_approval_id,
            related_milestone_id=ev.related_milestone_id,
            payload_summary=ev.payload_summary,
            previous_event_hash=ev.previous_event_hash,
        )
        if ev.current_event_hash != recomputed:
            mismatches.append(
                {
                    "event_id": ev.id,
                    "issue": "current_event_hash_tampered",
                }
            )

        expected_prev_hash = ev.current_event_hash
        expected_seq += 1
        prev_bal = ev.new_balance_paise

    return {
        "is_valid": len(mismatches) == 0,
        "event_count": len(events),
        "mismatches": mismatches,
        "tamper_evident_note": (
            "SHA-256 hash chaining detects post-hoc modifications to event rows; "
            "it is tamper-evident rather than an external immutable blockchain."
        ),
    }


def verify_ledger_integrity(db: Session, escrow_id: int) -> dict[str, Any]:
    events = (
        db.query(TransactionEvent)
        .filter(TransactionEvent.escrow_account_id == escrow_id)
        .order_by(TransactionEvent.event_sequence.asc(), TransactionEvent.id.asc())
        .all()
    )
    res = verify_events_chain(events)
    res["escrow_id"] = escrow_id
    return res


def reconcile_escrow_account(db: Session, escrow: EscrowAccount) -> dict[str, Any]:
    """Verify the strict accounting invariant across escrow balances and milestones."""
    expected_funded = (
        escrow.remaining_balance_paise
        + escrow.total_released_artisan_paise
        + escrow.total_commission_released_paise
        + escrow.total_refunded_paise
    )
    milestones = (
        db.query(EscrowMilestone)
        .filter(EscrowMilestone.escrow_account_id == escrow.id)
        .order_by(EscrowMilestone.sequence_order.asc())
        .all()
    )
    milestone_sum = sum(m.amount_paise for m in milestones)
    released_milestone_sum = sum(m.amount_paise for m in milestones if m.release_status == "RELEASED")

    discrepancies: list[str] = []
    if escrow.total_funded_paise != expected_funded:
        discrepancies.append(
            f"Funding invariant broken: total_funded ({escrow.total_funded_paise}) != accounted ({expected_funded})"
        )
    if escrow.remaining_balance_paise < 0:
        discrepancies.append(f"Negative remaining balance: {escrow.remaining_balance_paise}")
    if milestone_sum != escrow.artisan_entitlement_paise:
        discrepancies.append(
            f"Milestone allocation sum ({milestone_sum}) != artisan_entitlement ({escrow.artisan_entitlement_paise})"
        )
    if escrow.status not in ("PARTIALLY_REFUNDED", "REFUNDED") and released_milestone_sum > escrow.total_released_artisan_paise:
        discrepancies.append(
            f"Released milestone sum ({released_milestone_sum}) exceeds total_released_artisan ({escrow.total_released_artisan_paise})"
        )

    return {
        "escrow_id": escrow.id,
        "order_id": escrow.order_id,
        "status": escrow.status,
        "is_balanced": len(discrepancies) == 0,
        "total_funded_paise": escrow.total_funded_paise,
        "remaining_balance_paise": escrow.remaining_balance_paise,
        "total_released_artisan_paise": escrow.total_released_artisan_paise,
        "total_commission_released_paise": escrow.total_commission_released_paise,
        "total_refunded_paise": escrow.total_refunded_paise,
        "accounted_total_paise": expected_funded,
        "milestone_allocation_sum_paise": milestone_sum,
        "artisan_entitlement_paise": escrow.artisan_entitlement_paise,
        "discrepancies": discrepancies,
        "is_simulated": escrow.is_simulated,
    }
