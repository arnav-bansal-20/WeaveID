from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import DbSession, WeaverUser
from app.core.errors import NotFound
from app.models.user import WeaverProfile
from app.schemas.weaver import WeaverProfileOut, WeaverProfileUpdate
from app.services.audit import record_audit

router = APIRouter(prefix="/weavers", tags=["weavers"])


@router.get("/me/profile", response_model=WeaverProfileOut)
def get_my_profile(weaver: WeaverUser, db: DbSession) -> WeaverProfileOut:
    profile = db.get(WeaverProfile, weaver.id)
    if not profile:
        profile = WeaverProfile(user_id=weaver.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return WeaverProfileOut.model_validate(profile)


@router.put("/me/profile", response_model=WeaverProfileOut)
def update_my_profile(body: WeaverProfileUpdate, weaver: WeaverUser, db: DbSession) -> WeaverProfileOut:
    profile = db.get(WeaverProfile, weaver.id)
    if not profile:
        profile = WeaverProfile(user_id=weaver.id)
        db.add(profile)
    profile.region = body.region
    profile.craft = body.craft
    profile.bio = body.bio
    profile.loom_type = body.loom_type
    record_audit(db, actor=weaver, action="weaver.profile_update", entity_type="weaver_profile", entity_id=weaver.id)
    db.commit()
    db.refresh(profile)
    return WeaverProfileOut.model_validate(profile)


@router.get("/{weaver_id}/profile", response_model=WeaverProfileOut)
def get_public_profile(weaver_id: uuid.UUID, db: DbSession) -> WeaverProfileOut:
    profile = db.get(WeaverProfile, weaver_id)
    if not profile:
        raise NotFound("weaver profile not found")
    return WeaverProfileOut.model_validate(profile)
