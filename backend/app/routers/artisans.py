"""Artisan profile management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import ArtisanProfile, User
from app.schemas.artisan import ArtisanProfileResponse, ArtisanProfileUpdateRequest
from app.security.deps import require_roles

router = APIRouter(prefix="/api/artisans", tags=["artisans"])


def _get_artisan_profile(db: Session, user: User) -> ArtisanProfile:
    profile = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == user.id).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artisan profile not found")
    return profile


def _to_response(profile: ArtisanProfile) -> ArtisanProfileResponse:
    return ArtisanProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        display_name=profile.display_name,
        village_or_town=profile.village_or_town,
        state=profile.state,
        preferred_language=profile.preferred_language,
        textile_specialization=profile.textile_specialization,
        production_capacity_monthly=profile.production_capacity_monthly,
        contact_phone=profile.contact_phone,
        contact_notes=profile.contact_notes,
        profile_status=profile.profile_status,
    )


@router.get("/me", response_model=ArtisanProfileResponse)
def get_my_artisan_profile(
    current_user: User = Depends(require_roles("artisan")),
    db: Session = Depends(get_db),
) -> ArtisanProfileResponse:
    return _to_response(_get_artisan_profile(db, current_user))


@router.patch("/me", response_model=ArtisanProfileResponse)
def update_my_artisan_profile(
    payload: ArtisanProfileUpdateRequest,
    current_user: User = Depends(require_roles("artisan")),
    db: Session = Depends(get_db),
) -> ArtisanProfileResponse:
    profile = _get_artisan_profile(db, current_user)
    updates = payload.model_dump(exclude_unset=True)
    for key, val in updates.items():
        setattr(profile, key, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(profile)
    return _to_response(profile)
