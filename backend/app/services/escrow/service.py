"""Transactional escrow operations with row locking, optimistic version check, and append-only audit."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, Forbidden, NotFound, Unprocessable
from app.models.audit import WebhookEvent
from app.models.commission import Commission, Dispute, Payment
from app.models.enums import (
    DisputeStatus,
    EscrowState,
    FingerprintStatus,
    ImagePurpose,
    ListingStatus,
    PaymentKind,
    Role,
)
from app.models.fingerprint import Fingerprint
from app.models.listing import Listing
from app.models.user import User
from app.services.audit import record_audit
from app.services.escrow.state_machine import assert_transition_allowed
from app.services.fingerprint import verify_fingerprint
from app.services.images import get_image_for_owner
from app.services.ml.base import PatchEmbedder
from app.services.payments.base import PaymentProvider, VerifiedWebhookEvent
from app.services.storage import ObjectStorage


def compute_tranches(total_paise: int) -> tuple[int, int]:
    bps = get_settings().yarn_tranche_bps
    yarn = (total_paise * bps) // 10_000
    return yarn, total_paise - yarn


def get_commission_for_party(db: Session, commission_id: uuid.UUID, user: User) -> Commission:
    c = db.get(Commission, commission_id)
    if not c:
        raise NotFound("commission not found")
    if user.role != Role.ADMIN.value and user.id not in (c.buyer_id, c.weaver_id):
        raise Forbidden("you are not a party to this commission")
    return c


def _lock_commission(db: Session, commission_id: uuid.UUID, user: User | None) -> Commission:
    c = db.scalar(select(Commission).where(Commission.id == commission_id).with_for_update())
    if not c:
        raise NotFound("commission not found")
    if user is not None and user.role != Role.ADMIN.value and user.id not in (c.buyer_id, c.weaver_id):
        raise Forbidden("you are not a party to this commission")
    return c


def _apply_state_change(
    db: Session,
    c: Commission,
    *,
    target: EscrowState,
    actor: User | None,
    actor_role: str,
    action: str,
    extra_values: dict[str, Any] | None = None,
    audit_meta: dict[str, Any] | None = None,
) -> Commission:
    prev_state = c.state
    assert_transition_allowed(prev_state, target, actor_role)
    expected_version = c.version

    values: dict[str, Any] = {"state": target.value, "version": expected_version + 1}
    if extra_values:
        values.update(extra_values)

    res = db.execute(
        update(Commission)
        .where(Commission.id == c.id, Commission.version == expected_version)
        .values(**values)
    )
    if res.rowcount != 1:
        raise Conflict("concurrent modification detected; retry with a fresh read", code="concurrent_modification")

    record_audit(
        db,
        actor=actor,
        actor_role=actor_role,
        action=action,
        entity_type="commission",
        entity_id=c.id,
        from_state=prev_state,
        to_state=target.value,
        meta=audit_meta,
    )
    db.expire(c)
    return db.get(Commission, c.id)  # type: ignore[return-value]


def create_commission_from_listing(
    db: Session,
    *,
    buyer: User,
    listing_id: uuid.UUID,
    notes: str,
) -> Commission:
    listing = db.get(Listing, listing_id)
    if not listing or listing.status != ListingStatus.PUBLISHED.value:
        raise NotFound("published listing not found")
    if listing.weaver_id == buyer.id:
        raise Unprocessable("cannot commission your own listing")

    fp = db.scalar(
        select(Fingerprint)
        .where(Fingerprint.listing_id == listing.id, Fingerprint.status == FingerprintStatus.ACTIVE.value)
        .order_by(Fingerprint.created_at.desc())
    )
    yarn, final = compute_tranches(listing.price_paise)
    c = Commission(
        listing_id=listing.id,
        buyer_id=buyer.id,
        weaver_id=listing.weaver_id,
        fingerprint_id=fp.id if fp else None,
        notes=notes,
        total_paise=listing.price_paise,
        yarn_tranche_paise=yarn,
        final_tranche_paise=final,
        state=EscrowState.CREATED.value,
    )
    db.add(c)
    db.flush()
    record_audit(
        db,
        actor=buyer,
        action="commission.create",
        entity_type="commission",
        entity_id=c.id,
        to_state=c.state,
        meta={"total_paise": c.total_paise, "listing_id": str(listing.id)},
    )
    db.commit()
    db.refresh(c)
    return c


def attach_fingerprint(db: Session, *, weaver: User, commission_id: uuid.UUID, fingerprint_id: uuid.UUID) -> Commission:
    c = _lock_commission(db, commission_id, weaver)
    if c.weaver_id != weaver.id:
        raise Forbidden("only the commission's weaver can attach its fabric fingerprint")
    if EscrowState(c.state) not in {
        EscrowState.CREATED,
        EscrowState.FUNDED,
        EscrowState.YARN_RELEASED,
        EscrowState.PROGRESS_SUBMITTED,
    }:
        raise Conflict("cannot change fingerprint in current commission state")

    fp = db.get(Fingerprint, fingerprint_id)
    if not fp or fp.status != FingerprintStatus.ACTIVE.value:
        raise NotFound("active fingerprint not found")
    if fp.weaver_id != weaver.id:
        raise Forbidden("you do not own this fingerprint")

    c.fingerprint_id = fp.id
    record_audit(
        db,
        actor=weaver,
        action="commission.attach_fingerprint",
        entity_type="commission",
        entity_id=c.id,
        from_state=c.state,
        to_state=c.state,
        meta={"fingerprint_id": str(fp.id)},
    )
    db.commit()
    db.refresh(c)
    return c


def fund_commission(db: Session, *, buyer: User, commission_id: uuid.UUID, provider: PaymentProvider) -> Commission:
    c = _lock_commission(db, commission_id, buyer)
    if c.buyer_id != buyer.id:
        raise Forbidden("only the commission's buyer can fund it")
    assert_transition_allowed(c.state, EscrowState.FUNDED, "buyer")

    receipt = provider.collect_escrow_funds(commission_id=c.id, amount_paise=c.total_paise)
    db.add(
        Payment(
            commission_id=c.id,
            kind=PaymentKind.FUND.value,
            amount_paise=c.total_paise,
            provider=receipt.provider,
            provider_ref=receipt.provider_ref,
            status=receipt.status,
        )
    )
    if receipt.status == "succeeded":
        c = _apply_state_change(
            db,
            c,
            target=EscrowState.FUNDED,
            actor=buyer,
            actor_role="buyer",
            action="escrow.fund",
            extra_values={"funded_paise": c.total_paise},
            audit_meta={"amount_paise": c.total_paise, "provider_ref": receipt.provider_ref},
        )
    else:
        record_audit(
            db,
            actor=buyer,
            action="escrow.fund_initiated",
            entity_type="commission",
            entity_id=c.id,
            from_state=c.state,
            to_state=c.state,
            meta={"amount_paise": c.total_paise, "provider_ref": receipt.provider_ref},
        )
    return c


def handle_payment_webhook(db: Session, *, event: VerifiedWebhookEvent) -> Commission:
    # Deduplicate webhook event_id inside the same transaction to defeat replay.
    db.add(WebhookEvent(provider=event.provider, event_id=event.event_id))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = db.get(Commission, event.commission_id)
        if not existing:
            raise NotFound("commission not found") from None
        return existing

    c = _lock_commission(db, event.commission_id, None)
    if event.event_type == "payment.captured":
        if event.amount_paise != c.total_paise:
            raise Unprocessable("captured amount does not match commission total")
        if EscrowState(c.state) == EscrowState.FUNDED:
            db.commit()
            return c
        existing_pay = db.scalar(select(Payment).where(Payment.provider_ref == event.provider_ref))
        if existing_pay:
            existing_pay.status = "succeeded"
        else:
            db.add(
                Payment(
                    commission_id=c.id,
                    kind=PaymentKind.FUND.value,
                    amount_paise=event.amount_paise,
                    provider=event.provider,
                    provider_ref=event.provider_ref,
                    status="succeeded",
                )
            )
        c = _apply_state_change(
            db,
            c,
            target=EscrowState.FUNDED,
            actor=None,
            actor_role="system",
            action="escrow.webhook_funded",
            extra_values={"funded_paise": c.total_paise},
            audit_meta={"event_id": event.event_id, "provider_ref": event.provider_ref},
        )
    else:
        record_audit(
            db,
            actor=None,
            actor_role="system",
            action="escrow.webhook_payment_failed",
            entity_type="commission",
            entity_id=c.id,
            from_state=c.state,
            to_state=c.state,
            meta={"event_id": event.event_id, "provider_ref": event.provider_ref},
        )
    db.commit()
    return c


def release_yarn_tranche(
    db: Session, *, buyer: User, commission_id: uuid.UUID, provider: PaymentProvider
) -> Commission:
    c = _lock_commission(db, commission_id, buyer)
    if c.buyer_id != buyer.id:
        raise Forbidden("only the commission's buyer can release the yarn tranche")
    assert_transition_allowed(c.state, EscrowState.YARN_RELEASED, "buyer")

    amount = c.yarn_tranche_paise
    if c.released_paise + amount > c.funded_paise:
        raise Conflict("insufficient escrow balance")

    receipt = provider.release_payout(commission_id=c.id, weaver_id=c.weaver_id, amount_paise=amount)
    db.add(
        Payment(
            commission_id=c.id,
            kind=PaymentKind.RELEASE.value,
            amount_paise=amount,
            provider=receipt.provider,
            provider_ref=receipt.provider_ref,
            status=receipt.status,
        )
    )
    return _apply_state_change(
        db,
        c,
        target=EscrowState.YARN_RELEASED,
        actor=buyer,
        actor_role="buyer",
        action="escrow.release_yarn",
        extra_values={"released_paise": c.released_paise + amount},
        audit_meta={"amount_paise": amount, "provider_ref": receipt.provider_ref},
    )


def submit_progress(db: Session, *, weaver: User, commission_id: uuid.UUID, image_id: uuid.UUID) -> Commission:
    c = _lock_commission(db, commission_id, weaver)
    if c.weaver_id != weaver.id:
        raise Forbidden("only the commission's weaver can submit progress")
    assert_transition_allowed(c.state, EscrowState.PROGRESS_SUBMITTED, "weaver")

    img = get_image_for_owner(db, image_id, weaver, expected_purpose=ImagePurpose.PROGRESS)
    c = _apply_state_change(
        db,
        c,
        target=EscrowState.PROGRESS_SUBMITTED,
        actor=weaver,
        actor_role="weaver",
        action="escrow.submit_progress",
        extra_values={"progress_image_id": img.id},
        audit_meta={"progress_image_id": str(img.id)},
    )
    db.commit()
    return c


def verify_delivery(
    db: Session,
    *,
    buyer: User,
    commission_id: uuid.UUID,
    delivery_image_id: uuid.UUID,
    storage: ObjectStorage,
    embedder: PatchEmbedder,
) -> Commission:
    c = _lock_commission(db, commission_id, buyer)
    if c.buyer_id != buyer.id:
        raise Forbidden("only the commission's buyer can verify delivery")
    assert_transition_allowed(c.state, EscrowState.DELIVERED_VERIFIED, "buyer")
    if not c.fingerprint_id:
        raise Conflict("weaver has not attached a fabric fingerprint to this commission yet")

    ver = verify_fingerprint(
        db,
        actor=buyer,
        fingerprint_id=c.fingerprint_id,
        probe_image_id=delivery_image_id,
        commission_id=c.id,
        storage=storage,
        embedder=embedder,
        expected_purpose=ImagePurpose.DELIVERY,
        commit=False,
    )
    if not ver.passed:
        db.commit()
        raise Unprocessable(
            f"delivery photo did not match registered fabric fingerprint "
            f"(similarity {ver.similarity:.3f} < {ver.threshold:.3f})",
            code="fingerprint_mismatch",
        )

    c = _apply_state_change(
        db,
        c,
        target=EscrowState.DELIVERED_VERIFIED,
        actor=buyer,
        actor_role="buyer",
        action="escrow.verify_delivery",
        extra_values={"delivery_verification_id": ver.id},
        audit_meta={"verification_id": str(ver.id), "similarity": ver.similarity},
    )
    return c


def release_final(db: Session, *, buyer: User, commission_id: uuid.UUID, provider: PaymentProvider) -> Commission:
    c = _lock_commission(db, commission_id, buyer)
    if c.buyer_id != buyer.id:
        raise Forbidden("only the commission's buyer can release final payment")
    assert_transition_allowed(c.state, EscrowState.RELEASED, "buyer")

    remaining = c.funded_paise - c.released_paise - c.refunded_paise
    if remaining <= 0:
        raise Conflict("no unreleased funds remain")

    receipt = provider.release_payout(commission_id=c.id, weaver_id=c.weaver_id, amount_paise=remaining)
    db.add(
        Payment(
            commission_id=c.id,
            kind=PaymentKind.RELEASE.value,
            amount_paise=remaining,
            provider=receipt.provider,
            provider_ref=receipt.provider_ref,
            status=receipt.status,
        )
    )
    return _apply_state_change(
        db,
        c,
        target=EscrowState.RELEASED,
        actor=buyer,
        actor_role="buyer",
        action="escrow.release_final",
        extra_values={"released_paise": c.released_paise + remaining},
        audit_meta={"amount_paise": remaining, "provider_ref": receipt.provider_ref},
    )


def cancel_commission(
    db: Session, *, actor: User, commission_id: uuid.UUID, reason: str, provider: PaymentProvider
) -> Commission:
    c = _lock_commission(db, commission_id, actor)
    party_role = "buyer" if actor.id == c.buyer_id else "weaver"
    assert_transition_allowed(c.state, EscrowState.CANCELLED, party_role)

    refundable = c.funded_paise - c.released_paise - c.refunded_paise
    meta: dict[str, Any] = {"reason": reason, "refunded_paise": refundable}
    if refundable > 0:
        receipt = provider.refund_escrow(commission_id=c.id, buyer_id=c.buyer_id, amount_paise=refundable)
        db.add(
            Payment(
                commission_id=c.id,
                kind=PaymentKind.REFUND.value,
                amount_paise=refundable,
                provider=receipt.provider,
                provider_ref=receipt.provider_ref,
                status=receipt.status,
            )
        )
        meta["provider_ref"] = receipt.provider_ref

    return _apply_state_change(
        db,
        c,
        target=EscrowState.CANCELLED,
        actor=actor,
        actor_role=party_role,
        action="escrow.cancel",
        extra_values={"refunded_paise": c.refunded_paise + refundable},
        audit_meta=meta,
    )


def open_dispute(db: Session, *, actor: User, commission_id: uuid.UUID, reason: str) -> tuple[Commission, Dispute]:
    c = _lock_commission(db, commission_id, actor)
    party_role = "buyer" if actor.id == c.buyer_id else "weaver"
    prev_state = c.state
    c = _apply_state_change(
        db,
        c,
        target=EscrowState.DISPUTED,
        actor=actor,
        actor_role=party_role,
        action="escrow.dispute_open",
        extra_values={"state_before_dispute": prev_state},
        audit_meta={"reason": reason},
    )
    dispute = Dispute(commission_id=c.id, opened_by=actor.id, reason=reason, status=DisputeStatus.OPEN.value)
    db.add(dispute)
    db.commit()
    db.refresh(dispute)
    return c, dispute


def resolve_dispute(
    db: Session,
    *,
    admin: User,
    dispute_id: uuid.UUID,
    outcome: DisputeStatus,
    resolution_note: str,
    provider: PaymentProvider,
) -> tuple[Commission, Dispute]:
    dispute = db.scalar(select(Dispute).where(Dispute.id == dispute_id).with_for_update())
    if not dispute:
        raise NotFound("dispute not found")
    if dispute.status != DisputeStatus.OPEN.value:
        raise Conflict("dispute is already resolved")
    if outcome not in (DisputeStatus.RESOLVED_RELEASE, DisputeStatus.RESOLVED_REFUND):
        raise Unprocessable("outcome must be resolved_release or resolved_refund")

    c = _lock_commission(db, dispute.commission_id, admin)
    remaining = c.funded_paise - c.released_paise - c.refunded_paise

    if outcome == DisputeStatus.RESOLVED_RELEASE:
        target = EscrowState.RELEASED
        extra = {"released_paise": c.released_paise + remaining}
        if remaining > 0:
            r = provider.release_payout(commission_id=c.id, weaver_id=c.weaver_id, amount_paise=remaining)
            db.add(
                Payment(
                    commission_id=c.id,
                    kind=PaymentKind.RELEASE.value,
                    amount_paise=remaining,
                    provider=r.provider,
                    provider_ref=r.provider_ref,
                    status=r.status,
                )
            )
    else:
        target = EscrowState.CANCELLED
        extra = {"refunded_paise": c.refunded_paise + remaining}
        if remaining > 0:
            r = provider.refund_escrow(commission_id=c.id, buyer_id=c.buyer_id, amount_paise=remaining)
            db.add(
                Payment(
                    commission_id=c.id,
                    kind=PaymentKind.REFUND.value,
                    amount_paise=remaining,
                    provider=r.provider,
                    provider_ref=r.provider_ref,
                    status=r.status,
                )
            )

    dispute.status = outcome.value
    dispute.resolved_by = admin.id
    dispute.resolution_note = resolution_note

    c = _apply_state_change(
        db,
        c,
        target=target,
        actor=admin,
        actor_role="admin",
        action="escrow.dispute_resolve",
        extra_values=extra,
        audit_meta={"dispute_id": str(dispute.id), "outcome": outcome.value, "amount_paise": remaining},
    )
    return c, dispute
