from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import NegotiationStatus


class Negotiation(Base, TimestampMixin):
    __tablename__ = "negotiations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("listings.id", ondelete="RESTRICT"), index=True)
    buyer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    weaver_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    status: Mapped[str] = mapped_column(String(16), default=NegotiationStatus.OPEN.value, nullable=False)
    agreed_price_paise: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    offers: Mapped[list[Offer]] = relationship(
        back_populates="negotiation", cascade="all, delete-orphan", order_by="Offer.created_at"
    )


class Offer(Base):
    __tablename__ = "offers"
    __table_args__ = (CheckConstraint("amount_paise > 0", name="ck_offers_amount_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    negotiation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("negotiations.id", ondelete="CASCADE"), index=True
    )
    by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"))
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    message: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    negotiation: Mapped[Negotiation] = relationship(back_populates="offers")
