"""Simulated milestone-based escrow, evidence, ledger, delivery, dispute, and notification ORM models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DDL, DateTime, ForeignKey, Index, Integer, String, Text, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EscrowAccount(Base):
    __tablename__ = "escrow_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    artisan_id: Mapped[int | None] = mapped_column(
        ForeignKey("artisan_profiles.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    buyer_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("buyer_profiles.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    total_order_amount_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    commission_rate_bps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    platform_commission_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    artisan_entitlement_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_funded_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_held_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    remaining_balance_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    released_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_released_artisan_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_commission_released_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_refunded_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="AWAITING_FUNDING", nullable=False, index=True)
    milestone_config_snapshot: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    funding_idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    record_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    funded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    milestones: Mapped[list[EscrowMilestone]] = relationship(
        "EscrowMilestone",
        back_populates="escrow_account",
        cascade="all, delete-orphan",
        order_by="EscrowMilestone.sequence_order",
    )
    transaction_events: Mapped[list[TransactionEvent]] = relationship(
        "TransactionEvent",
        back_populates="escrow_account",
        cascade="all, delete-orphan",
    )
    disputes: Mapped[list[Dispute]] = relationship(
        "Dispute",
        back_populates="escrow_account",
        cascade="all, delete-orphan",
    )


class EscrowMilestone(Base):
    __tablename__ = "escrow_milestones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    escrow_account_id: Mapped[int] = mapped_column(
        ForeignKey("escrow_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_id: Mapped[int | None] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=True, index=True
    )
    milestone_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    milestone_type: Mapped[str] = mapped_column(String(48), nullable=False)
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False)
    percentage_allocation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    required_evidence_type: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    evidence_submission_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(48), default="NOT_REQUIRED", nullable=False)
    approval_request_id: Mapped[int | None] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    release_status: Mapped[str] = mapped_column(String(32), default="LOCKED", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False, index=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    decision_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    release_idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    record_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    escrow_account: Mapped[EscrowAccount] = relationship("EscrowAccount", back_populates="milestones")
    evidences: Mapped[list[MilestoneEvidence]] = relationship(
        "MilestoneEvidence",
        back_populates="milestone",
        cascade="all, delete-orphan",
    )


class MilestoneEvidence(Base):
    __tablename__ = "milestone_evidences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    milestone_id: Mapped[int] = mapped_column(
        ForeignKey("escrow_milestones.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submitted_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_comments: Mapped[str] = mapped_column(Text, default="", nullable=False)

    milestone: Mapped[EscrowMilestone] = relationship("EscrowMilestone", back_populates="evidences")


class TransactionEvent(Base):
    __tablename__ = "transaction_events"
    __table_args__ = (
        Index("ix_tx_events_escrow_seq", "escrow_account_id", "event_sequence"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    escrow_account_id: Mapped[int] = mapped_column(
        ForeignKey("escrow_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_id: Mapped[int | None] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=True, index=True
    )
    event_sequence: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str] = mapped_column(String(32), default="system", nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    previous_balance_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_balance_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    related_approval_id: Mapped[int | None] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True
    )
    related_milestone_id: Mapped[int | None] = mapped_column(
        ForeignKey("escrow_milestones.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    payload_summary: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    previous_event_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    current_event_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    escrow_account: Mapped[EscrowAccount] = relationship(
        "EscrowAccount", back_populates="transaction_events"
    )


event.listen(
    TransactionEvent.__table__,
    "after_create",
    DDL(
        """
        CREATE TRIGGER IF NOT EXISTS trg_transaction_events_no_update
        BEFORE UPDATE ON transaction_events
        BEGIN
            SELECT RAISE(ABORT, 'transaction_events is append-only; updates are forbidden');
        END;
        """
    ),
)

event.listen(
    TransactionEvent.__table__,
    "after_create",
    DDL(
        """
        CREATE TRIGGER IF NOT EXISTS trg_transaction_events_no_delete
        BEFORE DELETE ON transaction_events
        BEGIN
            SELECT RAISE(ABORT, 'transaction_events is append-only; deletions are forbidden');
        END;
        """
    ),
)


class OrderDelivery(Base):
    __tablename__ = "order_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    registered_fingerprint_id: Mapped[int | None] = mapped_column(
        ForeignKey("fabric_fingerprints.id", ondelete="SET NULL"), nullable=True, index=True
    )
    fingerprint_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dispatched_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    dispatch_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    shipping_reference: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    courier_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    expected_delivery_date: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    final_product_evidence_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    receipt_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    receipt_confirmed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    receipt_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    latest_verification_id: Mapped[int | None] = mapped_column(
        ForeignKey("verification_records.id", ondelete="SET NULL"), nullable=True
    )
    verification_status: Mapped[str] = mapped_column(String(48), default="NOT_STARTED", nullable=False)
    manual_review_outcome: Mapped[str | None] = mapped_column(String(64), nullable=True)
    manual_review_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    delivery_accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    delivery_accepted_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    delivery_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class Dispute(Base):
    __tablename__ = "disputes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    escrow_account_id: Mapped[int] = mapped_column(
        ForeignKey("escrow_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raised_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False, index=True)
    assigned_reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_outcome: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    resolution_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    approval_request_id: Mapped[int | None] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    escrow_account: Mapped[EscrowAccount] = relationship("EscrowAccount", back_populates="disputes")
    evidences: Mapped[list[DisputeEvidence]] = relationship(
        "DisputeEvidence",
        back_populates="dispute",
        cascade="all, delete-orphan",
    )


class DisputeEvidence(Base):
    __tablename__ = "dispute_evidences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dispute_id: Mapped[int] = mapped_column(
        ForeignKey("disputes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submitted_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    dispute: Mapped[Dispute] = relationship("Dispute", back_populates="evidences")


class LocalNotification(Base):
    __tablename__ = "local_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    related_order_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    related_escrow_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
