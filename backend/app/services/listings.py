"""Listing lifecycle with server-enforced weaver approval gate: draft -> approved -> published."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, NotFound, Unprocessable
from app.models.enums import ImagePurpose, ListingStatus, Role
from app.models.listing import Listing, ListingImage
from app.models.user import User
from app.services.audit import record_audit
from app.services.images import get_image_for_owner


def get_listing_visible_to(db: Session, listing_id: uuid.UUID, viewer: User | None) -> Listing:
    listing = db.get(Listing, listing_id)
    if not listing:
        raise NotFound("listing not found")
    if listing.status == ListingStatus.PUBLISHED.value:
        return listing
    if viewer and (viewer.id == listing.weaver_id or viewer.role == Role.ADMIN.value):
        return listing
    raise NotFound("listing not found")


def _get_owned_listing(db: Session, listing_id: uuid.UUID, weaver: User) -> Listing:
    listing = db.scalar(select(Listing).where(Listing.id == listing_id).with_for_update())
    if not listing:
        raise NotFound("listing not found")
    if listing.weaver_id != weaver.id:
        # Strict weaver approval gate: not even an admin can approve/publish/reprice on a weaver's behalf.
        raise Forbidden("only the owning weaver can modify or approve this listing")
    return listing


def create_listing(
    db: Session,
    *,
    weaver: User,
    title: str,
    description: str,
    material: str,
    weave_type: str,
    price_paise: int,
    price_floor_paise: int,
    max_discount_bps: int,
    lead_time_days: int,
    image_ids: list[uuid.UUID],
) -> Listing:
    if price_floor_paise > price_paise:
        raise Unprocessable("price_floor_paise cannot exceed price_paise")

    listing = Listing(
        weaver_id=weaver.id,
        title=title,
        description=description,
        material=material,
        weave_type=weave_type,
        price_paise=price_paise,
        price_floor_paise=price_floor_paise,
        max_discount_bps=max_discount_bps,
        lead_time_days=lead_time_days,
        status=ListingStatus.DRAFT.value,
    )
    db.add(listing)
    db.flush()

    for pos, img_id in enumerate(image_ids):
        img = get_image_for_owner(db, img_id, weaver, expected_purpose=ImagePurpose.LISTING)
        db.add(ListingImage(listing_id=listing.id, image_id=img.id, position=pos))

    record_audit(
        db,
        actor=weaver,
        action="listing.create",
        entity_type="listing",
        entity_id=listing.id,
        to_state=listing.status,
        meta={"price_paise": price_paise},
    )
    db.commit()
    db.refresh(listing)
    return listing


def update_listing(db: Session, *, weaver: User, listing_id: uuid.UUID, patch: dict[str, Any]) -> Listing:
    listing = _get_owned_listing(db, listing_id, weaver)
    if listing.status == ListingStatus.ARCHIVED.value:
        raise Conflict("archived listings cannot be edited")

    prev_status = listing.status
    new_price = patch.get("price_paise", listing.price_paise)
    new_floor = patch.get("price_floor_paise", listing.price_floor_paise)
    if new_floor > new_price:
        raise Unprocessable("price_floor_paise cannot exceed price_paise")

    binding_changed = any(
        k in patch and patch[k] != getattr(listing, k)
        for k in ("price_paise", "price_floor_paise", "max_discount_bps", "material", "title")
    )
    for k, v in patch.items():
        setattr(listing, k, v)

    # Editing any binding commercial field forces the listing back to DRAFT so re-approval is required.
    if binding_changed and listing.status in (ListingStatus.APPROVED.value, ListingStatus.PUBLISHED.value):
        listing.status = ListingStatus.DRAFT.value
        listing.approved_at = None
        listing.published_at = None

    listing.version += 1
    record_audit(
        db,
        actor=weaver,
        action="listing.update",
        entity_type="listing",
        entity_id=listing.id,
        from_state=prev_status,
        to_state=listing.status,
        meta={"binding_changed": binding_changed},
    )
    db.commit()
    db.refresh(listing)
    return listing


def approve_listing(db: Session, *, weaver: User, listing_id: uuid.UUID) -> Listing:
    listing = _get_owned_listing(db, listing_id, weaver)
    if listing.status != ListingStatus.DRAFT.value:
        raise Conflict(f"only draft listings can be approved (current: {listing.status})")
    prev = listing.status
    listing.status = ListingStatus.APPROVED.value
    listing.approved_at = datetime.now(UTC)
    listing.version += 1
    record_audit(
        db,
        actor=weaver,
        action="listing.approve",
        entity_type="listing",
        entity_id=listing.id,
        from_state=prev,
        to_state=listing.status,
    )
    db.commit()
    db.refresh(listing)
    return listing


def publish_listing(db: Session, *, weaver: User, listing_id: uuid.UUID) -> Listing:
    listing = _get_owned_listing(db, listing_id, weaver)
    if listing.status != ListingStatus.APPROVED.value:
        raise Conflict("listing must be explicitly approved by the weaver before publishing")
    prev = listing.status
    listing.status = ListingStatus.PUBLISHED.value
    listing.published_at = datetime.now(UTC)
    listing.version += 1
    record_audit(
        db,
        actor=weaver,
        action="listing.publish",
        entity_type="listing",
        entity_id=listing.id,
        from_state=prev,
        to_state=listing.status,
    )
    db.commit()
    db.refresh(listing)
    return listing


def archive_listing(db: Session, *, weaver: User, listing_id: uuid.UUID) -> Listing:
    listing = _get_owned_listing(db, listing_id, weaver)
    prev = listing.status
    listing.status = ListingStatus.ARCHIVED.value
    listing.version += 1
    record_audit(
        db,
        actor=weaver,
        action="listing.archive",
        entity_type="listing",
        entity_id=listing.id,
        from_state=prev,
        to_state=listing.status,
    )
    db.commit()
    db.refresh(listing)
    return listing
