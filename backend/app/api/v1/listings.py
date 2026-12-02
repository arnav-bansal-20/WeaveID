from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from app.api.deps import DbSession, OptionalUser, WeaverUser
from app.models.enums import ListingStatus, Role
from app.models.listing import Listing
from app.schemas.listing import ListingCreate, ListingOwnerOut, ListingPublicOut, ListingUpdate
from app.services import listings as listing_svc

router = APIRouter(prefix="/listings", tags=["listings"])


def _to_public(listing: Listing) -> ListingPublicOut:
    return ListingPublicOut(
        id=listing.id,
        weaver_id=listing.weaver_id,
        title=listing.title,
        description=listing.description,
        material=listing.material,
        weave_type=listing.weave_type,
        price_paise=listing.price_paise,
        lead_time_days=listing.lead_time_days,
        status=listing.status,
        published_at=listing.published_at,
        image_ids=[li.image_id for li in listing.images],
    )


def _to_owner(listing: Listing) -> ListingOwnerOut:
    return ListingOwnerOut(
        **_to_public(listing).model_dump(),
        price_floor_paise=listing.price_floor_paise,
        max_discount_bps=listing.max_discount_bps,
        approved_at=listing.approved_at,
        version=listing.version,
        created_at=listing.created_at,
        updated_at=listing.updated_at,
    )


@router.get("", response_model=list[ListingPublicOut])
def browse_published_listings(
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[ListingPublicOut]:
    rows = db.scalars(
        select(Listing)
        .where(Listing.status == ListingStatus.PUBLISHED.value)
        .order_by(Listing.published_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_public(r) for r in rows]


@router.get("/mine", response_model=list[ListingOwnerOut])
def list_my_listings(weaver: WeaverUser, db: DbSession) -> list[ListingOwnerOut]:
    rows = db.scalars(select(Listing).where(Listing.weaver_id == weaver.id).order_by(Listing.created_at.desc())).all()
    return [_to_owner(r) for r in rows]


@router.post("", response_model=ListingOwnerOut, status_code=status.HTTP_201_CREATED)
def create_listing(body: ListingCreate, weaver: WeaverUser, db: DbSession) -> ListingOwnerOut:
    listing = listing_svc.create_listing(db, weaver=weaver, **body.model_dump())
    return _to_owner(listing)


@router.get("/{listing_id}", response_model=ListingOwnerOut | ListingPublicOut)
def get_listing(listing_id: uuid.UUID, viewer: OptionalUser, db: DbSession) -> ListingOwnerOut | ListingPublicOut:
    listing = listing_svc.get_listing_visible_to(db, listing_id, viewer)
    if viewer and (viewer.id == listing.weaver_id or viewer.role == Role.ADMIN.value):
        return _to_owner(listing)
    return _to_public(listing)


@router.patch("/{listing_id}", response_model=ListingOwnerOut)
def update_listing(listing_id: uuid.UUID, body: ListingUpdate, weaver: WeaverUser, db: DbSession) -> ListingOwnerOut:
    patch = body.model_dump(exclude_unset=True)
    listing = listing_svc.update_listing(db, weaver=weaver, listing_id=listing_id, patch=patch)
    return _to_owner(listing)


@router.post("/{listing_id}/approve", response_model=ListingOwnerOut)
def approve_listing(listing_id: uuid.UUID, weaver: WeaverUser, db: DbSession) -> ListingOwnerOut:
    return _to_owner(listing_svc.approve_listing(db, weaver=weaver, listing_id=listing_id))


@router.post("/{listing_id}/publish", response_model=ListingOwnerOut)
def publish_listing(listing_id: uuid.UUID, weaver: WeaverUser, db: DbSession) -> ListingOwnerOut:
    return _to_owner(listing_svc.publish_listing(db, weaver=weaver, listing_id=listing_id))


@router.post("/{listing_id}/archive", response_model=ListingOwnerOut)
def archive_listing(listing_id: uuid.UUID, weaver: WeaverUser, db: DbSession) -> ListingOwnerOut:
    return _to_owner(listing_svc.archive_listing(db, weaver=weaver, listing_id=listing_id))
