"""Authentication and registration routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.user import ArtisanProfile, BuyerProfile, Role, User
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserSummary
from app.security.deps import get_current_user
from app.security.jwt import create_access_token
from app.security.password import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["authentication"])


def _get_or_create_role(db: Session, role_name: str) -> Role:
    role = db.query(Role).filter(Role.name == role_name).first()
    if role is None:
        role = Role(name=role_name, description=f"{role_name.title()} role")
        db.add(role)
        db.flush()
    return role


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    if payload.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-registration as administrator is not permitted",
        )

    normalized_email = payload.email.strip().lower()
    if db.query(User).filter(User.email == normalized_email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    role = _get_or_create_role(db, payload.role)
    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if payload.role == "artisan":
        db.add(
            ArtisanProfile(
                user_id=user.id,
                display_name=payload.full_name.strip(),
                village_or_town=payload.village_or_town.strip(),
                state=payload.state.strip(),
                preferred_language=payload.preferred_language.strip() or "hi",
            )
        )
    elif payload.role == "buyer":
        db.add(
            BuyerProfile(
                user_id=user.id,
                business_or_buyer_name=payload.full_name.strip(),
                buyer_type=payload.buyer_type.strip() or "individual",
                city=payload.city.strip(),
                state=payload.state.strip(),
                is_simulated=False,
                contact_email=normalized_email,
            )
        )

    db.commit()
    db.refresh(user)

    token, expires_in = create_access_token(user_id=user.id, role_name=role.name)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=role.name,
            is_active=user.is_active,
        ),
    )


@router.post("/login", response_model=TokenResponse)
def login_user(payload: UserLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    user = db.query(User).options(joinedload(User.role)).filter(User.email == normalized_email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    token, expires_in = create_access_token(user_id=user.id, role_name=user.role.name)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.name,
            is_active=user.is_active,
        ),
    )


@router.get("/me", response_model=UserSummary)
def get_me(current_user: User = Depends(get_current_user)) -> UserSummary:
    return UserSummary(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role.name,
        is_active=current_user.is_active,
    )
