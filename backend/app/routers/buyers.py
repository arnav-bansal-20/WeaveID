"""Buyer management routes: simulated buyer directory + authenticated real buyer profile & requirements."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.marketplace import BuyerRequirement
from app.models.user import BuyerProfile, User
from app.schemas.buyer import (
    BuyerPrivateProfileResponse,
    BuyerProfileResponse,
    BuyerProfileUpdateRequest,
    BuyerRequirementCreateRequest,
    BuyerRequirementResponse,
    BuyerRequirementUpdateRequest,
)
from app.security.deps import require_roles

router = APIRouter(prefix="/api/buyers", tags=["buyers"])


def _req_to_schema(r: BuyerRequirement) -> BuyerRequirementResponse:
    return BuyerRequirementResponse(
        id=r.id,
        product_category=r.product_category,
        textile_style=r.textile_style,
        fabric_preference=r.fabric_preference,
        budget_min_paise=r.budget_min_paise,
        budget_max_paise=r.budget_max_paise,
        quantity_min=r.quantity_min,
        quantity_max=r.quantity_max,
        manufacturing_preference=r.manufacturing_preference,
        authentication_required=r.authentication_required,
        is_active=r.is_active,
        is_simulated=r.is_simulated,
    )


def _get_buyer_profile(db: Session, user: User) -> BuyerProfile:
    bp = (
        db.query(BuyerProfile)
        .options(joinedload(BuyerProfile.requirements))
        .filter(BuyerProfile.user_id == user.id)
        .first()
    )
    if bp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer profile not found")
    return bp


@router.get("/simulated", response_model=list[BuyerProfileResponse])
def list_simulated_buyers(
    _current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
) -> list[BuyerProfileResponse]:
    profiles = (
        db.query(BuyerProfile)
        .options(joinedload(BuyerProfile.requirements))
        .filter(BuyerProfile.is_simulated.is_(True))
        .order_by(BuyerProfile.external_buyer_code.asc())
        .all()
    )
    return [
        BuyerProfileResponse(
            id=p.id,
            external_buyer_code=p.external_buyer_code,
            business_or_buyer_name=p.business_or_buyer_name,
            buyer_type=p.buyer_type,
            city=p.city,
            state=p.state,
            is_simulated=p.is_simulated,
            status=p.status,
            requirements=[_req_to_schema(r) for r in p.requirements],
        )
        for p in profiles
    ]


@router.get("/me", response_model=BuyerPrivateProfileResponse)
def get_my_buyer_profile(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
) -> BuyerPrivateProfileResponse:
    bp = _get_buyer_profile(db, current_user)
    return BuyerPrivateProfileResponse(
        id=bp.id,
        external_buyer_code=bp.external_buyer_code,
        business_or_buyer_name=bp.business_or_buyer_name,
        buyer_type=bp.buyer_type,
        city=bp.city,
        state=bp.state,
        is_simulated=bp.is_simulated,
        status=bp.status,
        contact_email=bp.contact_email,
        contact_phone=bp.contact_phone,
        requirements=[_req_to_schema(r) for r in bp.requirements],
    )


@router.patch("/me", response_model=BuyerPrivateProfileResponse)
def update_my_buyer_profile(
    payload: BuyerProfileUpdateRequest,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
) -> BuyerPrivateProfileResponse:
    bp = _get_buyer_profile(db, current_user)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(bp, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    db.refresh(bp)
    return BuyerPrivateProfileResponse(
        id=bp.id,
        external_buyer_code=bp.external_buyer_code,
        business_or_buyer_name=bp.business_or_buyer_name,
        buyer_type=bp.buyer_type,
        city=bp.city,
        state=bp.state,
        is_simulated=bp.is_simulated,
        status=bp.status,
        contact_email=bp.contact_email,
        contact_phone=bp.contact_phone,
        requirements=[_req_to_schema(r) for r in bp.requirements],
    )


@router.post("/requirements", response_model=BuyerRequirementResponse, status_code=status.HTTP_201_CREATED)
def create_buyer_requirement(
    payload: BuyerRequirementCreateRequest,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
) -> BuyerRequirementResponse:
    if payload.budget_min_paise > payload.budget_max_paise:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="budget_min cannot exceed budget_max")
    if payload.quantity_min > payload.quantity_max:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="quantity_min cannot exceed quantity_max")

    bp = _get_buyer_profile(db, current_user)
    req = BuyerRequirement(
        buyer_profile_id=bp.id,
        product_category=payload.product_category.strip(),
        textile_style=payload.textile_style.strip(),
        fabric_preference=payload.fabric_preference.strip(),
        budget_min_paise=payload.budget_min_paise,
        budget_max_paise=payload.budget_max_paise,
        quantity_min=payload.quantity_min,
        quantity_max=payload.quantity_max,
        manufacturing_preference=payload.manufacturing_preference.strip(),
        authentication_required=payload.authentication_required,
        is_active=True,
        is_simulated=False,
        source_reference="authenticated_buyer",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return _req_to_schema(req)


@router.get("/requirements", response_model=list[BuyerRequirementResponse])
def list_my_buyer_requirements(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
) -> list[BuyerRequirementResponse]:
    bp = _get_buyer_profile(db, current_user)
    rows = (
        db.query(BuyerRequirement)
        .filter(BuyerRequirement.buyer_profile_id == bp.id)
        .order_by(BuyerRequirement.id.desc())
        .all()
    )
    return [_req_to_schema(r) for r in rows]


@router.patch("/requirements/{req_id}", response_model=BuyerRequirementResponse)
def update_my_buyer_requirement(
    req_id: int,
    payload: BuyerRequirementUpdateRequest,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
) -> BuyerRequirementResponse:
    bp = _get_buyer_profile(db, current_user)
    req = db.get(BuyerRequirement, req_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer requirement not found")
    if req.buyer_profile_id != bp.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to modify this requirement")

    updates = payload.model_dump(exclude_unset=True)
    new_bmin = updates.get("budget_min_paise", req.budget_min_paise)
    new_bmax = updates.get("budget_max_paise", req.budget_max_paise)
    new_qmin = updates.get("quantity_min", req.quantity_min)
    new_qmax = updates.get("quantity_max", req.quantity_max)
    if new_bmin > new_bmax:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="budget_min cannot exceed budget_max")
    if new_qmin > new_qmax:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="quantity_min cannot exceed quantity_max")

    for k, v in updates.items():
        setattr(req, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    db.refresh(req)
    return _req_to_schema(req)


@router.delete("/requirements/{req_id}", status_code=status.HTTP_200_OK)
def delete_my_buyer_requirement(
    req_id: int,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    bp = _get_buyer_profile(db, current_user)
    req = db.get(BuyerRequirement, req_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer requirement not found")
    if req.buyer_profile_id != bp.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this requirement")
    db.delete(req)
    db.commit()
    return {"id": req_id, "deleted": True}
