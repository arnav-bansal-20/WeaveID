from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import ClassifierDep, CurrentUser, DbSession, EmbedderDep, StorageDep, WeaverUser
from app.core.errors import Forbidden, NotFound
from app.models.commission import Commission
from app.models.enums import ListingStatus, Role
from app.models.fingerprint import Fingerprint
from app.models.listing import Listing
from app.schemas.fingerprint import (
    FingerprintOut,
    FingerprintRegisterRequest,
    FingerprintVerificationOut,
    FingerprintVerifyRequest,
)
from app.services import fingerprint as fp_svc

router = APIRouter(prefix="/fingerprints", tags=["fingerprints"])


@router.post("", response_model=FingerprintOut, status_code=status.HTTP_201_CREATED)
def register_fingerprint(
    body: FingerprintRegisterRequest,
    weaver: WeaverUser,
    db: DbSession,
    storage: StorageDep,
    classifier: ClassifierDep,
    embedder: EmbedderDep,
) -> FingerprintOut:
    fp = fp_svc.register_fingerprint(
        db,
        weaver=weaver,
        image_id=body.image_id,
        listing_id=body.listing_id,
        patch_note=body.patch_note,
        storage=storage,
        classifier=classifier,
        embedder=embedder,
    )
    return FingerprintOut.model_validate(fp)


@router.get("/mine", response_model=list[FingerprintOut])
def list_my_fingerprints(weaver: WeaverUser, db: DbSession) -> list[FingerprintOut]:
    rows = db.scalars(
        select(Fingerprint).where(Fingerprint.weaver_id == weaver.id).order_by(Fingerprint.created_at.desc())
    ).all()
    return [FingerprintOut.model_validate(r) for r in rows]


def _assert_can_access_fingerprint(db, fp: Fingerprint, user) -> None:
    if user.id == fp.weaver_id or user.role == Role.ADMIN.value:
        return
    if fp.listing_id:
        listing = db.get(Listing, fp.listing_id)
        if listing and listing.status == ListingStatus.PUBLISHED.value:
            return
    comm = db.scalar(select(Commission).where(Commission.fingerprint_id == fp.id, Commission.buyer_id == user.id))
    if comm:
        return
    raise Forbidden("you do not have access to this fingerprint")


@router.get("/{fingerprint_id}", response_model=FingerprintOut)
def get_fingerprint(fingerprint_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FingerprintOut:
    fp = db.get(Fingerprint, fingerprint_id)
    if not fp:
        raise NotFound("fingerprint not found")
    _assert_can_access_fingerprint(db, fp, user)
    return FingerprintOut.model_validate(fp)


@router.post("/{fingerprint_id}/verify", response_model=FingerprintVerificationOut)
def verify_fingerprint(
    fingerprint_id: uuid.UUID,
    body: FingerprintVerifyRequest,
    user: CurrentUser,
    db: DbSession,
    storage: StorageDep,
    embedder: EmbedderDep,
) -> FingerprintVerificationOut:
    fp = db.get(Fingerprint, fingerprint_id)
    if not fp:
        raise NotFound("fingerprint not found")
    _assert_can_access_fingerprint(db, fp, user)
    ver = fp_svc.verify_fingerprint(
        db,
        actor=user,
        fingerprint_id=fingerprint_id,
        probe_image_id=body.probe_image_id,
        commission_id=None,
        storage=storage,
        embedder=embedder,
    )
    return FingerprintVerificationOut.model_validate(ver)
