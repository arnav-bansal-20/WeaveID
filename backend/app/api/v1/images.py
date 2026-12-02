from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, StorageDep, upload_rate_limit
from app.core.config import get_settings
from app.core.errors import Forbidden, NotFound
from app.models.commission import Commission
from app.models.enums import ImagePurpose, ListingStatus, Role
from app.models.image import Image
from app.models.listing import Listing, ListingImage
from app.models.user import User
from app.schemas.image import ImageOut, PresignedUrlOut
from app.services.images import store_uploaded_image

router = APIRouter(prefix="/images", tags=["images"])

_PURPOSE_ROLES: dict[ImagePurpose, set[str]] = {
    ImagePurpose.LISTING: {Role.WEAVER.value},
    ImagePurpose.FINGERPRINT: {Role.WEAVER.value},
    ImagePurpose.PROGRESS: {Role.WEAVER.value},
    ImagePurpose.DELIVERY: {Role.BUYER.value},
}


@router.post(
    "",
    response_model=ImageOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(upload_rate_limit)],
)
async def upload_image(
    user: CurrentUser,
    db: DbSession,
    storage: StorageDep,
    purpose: Annotated[ImagePurpose, Form()],
    file: Annotated[UploadFile, File()],
) -> ImageOut:
    if user.role not in _PURPOSE_ROLES[purpose]:
        raise Forbidden(f"role '{user.role}' cannot upload '{purpose.value}' images")
    img = await store_uploaded_image(db, storage, user=user, upload=file, purpose=purpose)
    return ImageOut.model_validate(img)


def _can_view_image(db, img: Image, viewer: User) -> bool:
    if viewer.id == img.owner_id or viewer.role == Role.ADMIN.value:
        return True
    # Buyers/visitors may view photos attached to a published listing.
    published_link = db.scalar(
        select(ListingImage.listing_id)
        .join(Listing, Listing.id == ListingImage.listing_id)
        .where(ListingImage.image_id == img.id, Listing.status == ListingStatus.PUBLISHED.value)
    )
    if published_link is not None:
        return True
    # Parties to a commission may view its progress photo.
    comm = db.scalar(select(Commission).where(Commission.progress_image_id == img.id))
    if comm and viewer.id in (comm.buyer_id, comm.weaver_id):
        return True
    return False


@router.get("/{image_id}/url", response_model=PresignedUrlOut)
def get_presigned_image_url(
    image_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    storage: StorageDep,
) -> PresignedUrlOut:
    img = db.get(Image, image_id)
    if not img:
        raise NotFound("image not found")
    if not _can_view_image(db, img, user):
        raise Forbidden("you do not have access to this image")
    ttl = get_settings().presign_ttl_seconds
    url = storage.presign_get(img.object_key, ttl)
    return PresignedUrlOut(image_id=img.id, url=url, expires_in=ttl)
