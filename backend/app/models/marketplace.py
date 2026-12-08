"""Marketplace ORM models: catalogue items, products, inventory, buyers, matching, negotiations, and orders."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CatalogueItem(Base):
    """Illustrative AI-generated clothing catalogue items (W001-W123). Separate from artisan products."""

    __tablename__ = "catalogue_items"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    gender: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    collection: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    image_path: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(64), default="generated_illustration_unverified", nullable=False
    )
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    manufacturing_method: Mapped[str] = mapped_column(String(64), default="unknown", nullable=False)
    origin_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    image_format: Mapped[str] = mapped_column(String(16), default="WEBP", nullable=False)
    image_width: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    source_batch: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reference_price_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    min_reference_price_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_reference_price_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    pricing_source: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    pricing_status: Mapped[str] = mapped_column(String(32), default="SIMULATED_DEMO_PRICE", nullable=False)
    fabric_material: Mapped[str] = mapped_column(String(100), default="Unspecified regional textile", nullable=False)
    textile_style: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Product(Base):
    """Artisan-owned marketplace product listing (always created as draft)."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    artisan_id: Mapped[int] = mapped_column(
        ForeignKey("artisan_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    catalogue_reference_id: Mapped[str | None] = mapped_column(
        ForeignKey("catalogue_items.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    clothing_category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    fabric_material: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    textile_style: Mapped[str] = mapped_column(String(100), default="unknown", nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(120), default="unknown", nullable=False, index=True)
    colour: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    manufacturing_claim: Mapped[str] = mapped_column(String(64), default="unknown", nullable=False)
    manufacturing_verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )

    production_cost_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    asking_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    minimum_acceptable_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    max_discount_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)

    listing_status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    artisan: Mapped["ArtisanProfile"] = relationship("ArtisanProfile", back_populates="products")
    images: Mapped[list[ProductImage]] = relationship(
        "ProductImage", back_populates="product", cascade="all, delete-orphan"
    )
    inventory: Mapped[ProductInventory | None] = relationship(
        "ProductInventory", back_populates="product", uselist=False, cascade="all, delete-orphan"
    )


class ProductImage(Base):
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    product: Mapped[Product] = relationship("Product", back_populates="images")


class ProductInventory(Base):
    __tablename__ = "product_inventory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    available_stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved_stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sold_stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    production_time_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    product: Mapped[Product] = relationship("Product", back_populates="inventory")


class BuyerRequirement(Base):
    __tablename__ = "buyer_requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    buyer_profile_id: Mapped[int] = mapped_column(
        ForeignKey("buyer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_category: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    textile_style: Mapped[str] = mapped_column(String(120), default="any", nullable=False)
    fabric_preference: Mapped[str] = mapped_column(String(80), default="any", nullable=False)
    budget_min_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_max_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_min: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    quantity_max: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    manufacturing_preference: Mapped[str] = mapped_column(String(64), default="any", nullable=False)
    authentication_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    source_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    buyer_profile: Mapped["BuyerProfile"] = relationship("BuyerProfile", back_populates="requirements")


class BuyerMatch(Base):
    __tablename__ = "buyer_matches"
    __table_args__ = (Index("ix_buyer_matches_product_req", "product_id", "buyer_requirement_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    buyer_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("buyer_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    buyer_requirement_id: Mapped[int] = mapped_column(
        ForeignKey("buyer_requirements.id", ondelete="CASCADE"), nullable=False, index=True
    )
    eligibility_status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    compatibility_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_product: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_fabric: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_price: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_manufacturing: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    proposed_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    suggested_unit_price_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_order_value_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    conditional_requirements: Mapped[str] = mapped_column(Text, default="", nullable=False)
    product_snapshot_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Negotiation(Base):
    __tablename__ = "negotiations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    buyer_profile_id: Mapped[int] = mapped_column(
        ForeignKey("buyer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    buyer_requirement_id: Mapped[int | None] = mapped_column(
        ForeignKey("buyer_requirements.id", ondelete="SET NULL"), nullable=True
    )
    match_id: Mapped[int | None] = mapped_column(
        ForeignKey("buyer_matches.id", ondelete="SET NULL"), nullable=True
    )
    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    initial_asking_price_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    offered_unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    counter_unit_price_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_unit_price_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    agreed_unit_price_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    agreed_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(48), default="open", nullable=False, index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    offers: Mapped[list[NegotiationOffer]] = relationship(
        "NegotiationOffer", back_populates="negotiation", cascade="all, delete-orphan"
    )


class NegotiationOffer(Base):
    """Immutable offer/counteroffer history entry inside a negotiation."""

    __tablename__ = "negotiation_offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    negotiation_id: Mapped[int] = mapped_column(
        ForeignKey("negotiations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    offered_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    offering_party: Mapped[str] = mapped_column(String(32), nullable=False)  # buyer|artisan|ai_suggestion|simulated_buyer
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    offer_status: Mapped[str] = mapped_column(String(48), default="PENDING", nullable=False, index=True)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    negotiation: Mapped[Negotiation] = relationship("Negotiation", back_populates="offers")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    buyer_profile_id: Mapped[int] = mapped_column(
        ForeignKey("buyer_profiles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    artisan_id: Mapped[int] = mapped_column(
        ForeignKey("artisan_profiles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    negotiation_id: Mapped[int | None] = mapped_column(
        ForeignKey("negotiations.id", ondelete="SET NULL"), nullable=True
    )
    offer_id: Mapped[int | None] = mapped_column(
        ForeignKey("negotiation_offers.id", ondelete="SET NULL"), nullable=True
    )
    approval_request_id: Mapped[int | None] = mapped_column(
        ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    commission_rate_bps: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    commission_amount_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_net_receipt_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    buyer_accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    buyer_acceptance_type: Mapped[str] = mapped_column(String(48), default="pending", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False, index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    items: Mapped[list[OrderItem]] = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    events: Mapped[list[OrderEvent]] = relationship("OrderEvent", back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total_paise: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped[Order] = relationship("Order", back_populates="items")


class OrderEvent(Base):
    """Append-only order state transition and inventory event history."""

    __tablename__ = "order_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    from_status: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    order: Mapped[Order] = relationship("Order", back_populates="events")
