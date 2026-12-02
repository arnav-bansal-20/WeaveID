from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import ListingStatus


class Listing(Base, TimestampMixin):
    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint("price_paise > 0", name="ck_listings_price_positive"),
        CheckConstraint(
            "price_floor_paise > 0 AND price_floor_paise <= price_paise",
            name="ck_listings_floor_le_price",
        ),
        CheckConstraint(
            "max_discount_bps >= 0 AND max_discount_bps <= 10000",
            name="ck_listings_discount_bps",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    weaver_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    material: Mapped[str] = mapped_column(String(80), nullable=False)
    weave_type: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    price_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    price_floor_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    max_discount_bps: Mapped[int] = mapped_column(Integer, default=1500, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default=ListingStatus.DRAFT.value, nullable=False, index=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    images: Mapped[list[ListingImage]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", order_by="ListingImage.position"
    )


class ListingImage(Base):
    __tablename__ = "listing_images"

    listing_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("listings.id", ondelete="CASCADE"), primary_key=True)
    image_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("images.id", ondelete="RESTRICT"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    listing: Mapped[Listing] = relationship(back_populates="images")
