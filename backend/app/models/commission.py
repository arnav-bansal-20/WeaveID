from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.enums import DisputeStatus, EscrowState


class Commission(Base, TimestampMixin):
    __tablename__ = "commissions"
    __table_args__ = (
        CheckConstraint("total_paise > 0", name="ck_commissions_total_positive"),
        CheckConstraint(
            "yarn_tranche_paise >= 0 AND final_tranche_paise >= 0 "
            "AND yarn_tranche_paise + final_tranche_paise = total_paise",
            name="ck_commissions_tranches_sum",
        ),
        CheckConstraint(
            "funded_paise >= 0 AND released_paise >= 0 AND refunded_paise >= 0 "
            "AND released_paise + refunded_paise <= funded_paise "
            "AND funded_paise <= total_paise",
            name="ck_commissions_money_conserved",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("listings.id", ondelete="RESTRICT"), index=True)
    negotiation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("negotiations.id", ondelete="SET NULL"), nullable=True
    )
    buyer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    weaver_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    fingerprint_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("fingerprints.id", ondelete="RESTRICT"), nullable=True
    )
    progress_image_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("images.id", ondelete="RESTRICT"), nullable=True
    )
    delivery_verification_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "fingerprint_verifications.id",
            ondelete="RESTRICT",
            use_alter=True,
            name="fk_commissions_delivery_verification",
        ),
        nullable=True,
    )
    notes: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    yarn_tranche_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    final_tranche_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    funded_paise: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    released_paise: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    refunded_paise: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    state: Mapped[str] = mapped_column(String(32), default=EscrowState.CREATED.value, nullable=False, index=True)
    state_before_dispute: Mapped[str | None] = mapped_column(String(32), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount_paise >= 0", name="ck_payments_amount_nonneg"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    commission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("commissions.id", ondelete="RESTRICT"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    provider: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_ref: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Dispute(Base, TimestampMixin):
    __tablename__ = "disputes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    commission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("commissions.id", ondelete="RESTRICT"), index=True
    )
    opened_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"))
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default=DisputeStatus.OPEN.value, nullable=False, index=True)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
