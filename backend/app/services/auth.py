"""Authentication service: registration, login with lockout/backoff, rotating refresh tokens."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, TooManyRequests, Unauthorized
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    password_needs_rehash,
    verify_password,
)
from app.models.enums import Role
from app.models.user import RefreshToken, User, WeaverProfile
from app.services.audit import record_audit


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def register_user(db: Session, *, email: str, password: str, role: Role, display_name: str) -> User:
    if role == Role.ADMIN:
        # Defense in depth — the request schema also rejects admin self-registration.
        raise Conflict("cannot self-register as admin")
    norm_email = email.strip().lower()
    user = User(
        email=norm_email,
        password_hash=hash_password(password),
        role=role.value,
        display_name=display_name.strip(),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflict("an account with this email already exists") from None

    if role == Role.WEAVER:
        db.add(WeaverProfile(user_id=user.id))

    record_audit(db, actor=user, action="auth.register", entity_type="user", entity_id=user.id, meta={"role": role})
    db.commit()
    db.refresh(user)
    return user


def _issue_tokens(db: Session, user: User, *, family_id: uuid.UUID | None = None) -> tuple[str, int, str, RefreshToken]:
    s = get_settings()
    now = datetime.now(UTC)
    access, ttl = create_access_token(user.id, user.role)
    raw_refresh = new_refresh_token()
    rt = RefreshToken(
        user_id=user.id,
        family_id=family_id or uuid.uuid4(),
        token_hash=hash_token(raw_refresh),
        expires_at=now + timedelta(days=s.refresh_token_ttl_days),
        created_at=now,
    )
    db.add(rt)
    db.flush()
    return access, ttl, raw_refresh, rt


def login(db: Session, *, email: str, password: str) -> tuple[User, str, int, str]:
    s = get_settings()
    now = datetime.now(UTC)
    norm_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == norm_email))

    if user and user.locked_until and _as_utc(user.locked_until) > now:
        retry = int((_as_utc(user.locked_until) - now).total_seconds()) + 1
        # Still burn a hash verify so locked vs unlocked timing is indistinguishable.
        verify_password(password, None)
        raise TooManyRequests(retry_after=retry, message="account temporarily locked after failed sign-in attempts")

    ok = verify_password(password, user.password_hash if user else None)
    if not user or not ok or not user.is_active:
        if user:
            user.failed_login_count += 1
            over = user.failed_login_count - s.login_max_failures
            if over >= 0:
                backoff = min(s.login_lockout_base_seconds * (2**over), s.login_lockout_max_seconds)
                user.locked_until = now + timedelta(seconds=backoff)
            record_audit(
                db,
                actor=user,
                action="auth.login_failed",
                entity_type="user",
                entity_id=user.id,
                meta={"failures": user.failed_login_count},
            )
            db.commit()
        raise Unauthorized("invalid credentials")

    user.failed_login_count = 0
    user.locked_until = None
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    access, ttl, raw_refresh, _ = _issue_tokens(db, user)
    record_audit(db, actor=user, action="auth.login", entity_type="user", entity_id=user.id)
    db.commit()
    return user, access, ttl, raw_refresh


def rotate_refresh_token(db: Session, *, raw_token: str) -> tuple[str, int, str]:
    now = datetime.now(UTC)
    digest = hash_token(raw_token)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == digest).with_for_update())
    if not stored:
        raise Unauthorized("invalid refresh token")

    if stored.revoked_at is not None:
        # Presenting a previously rotated/revoked token signals theft -> revoke the entire family.
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == stored.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        record_audit(
            db,
            actor=None,
            actor_role="system",
            action="auth.refresh_reuse_detected",
            entity_type="user",
            entity_id=stored.user_id,
            meta={"family_id": str(stored.family_id)},
        )
        db.commit()
        raise Unauthorized("refresh token revoked")

    if _as_utc(stored.expires_at) <= now:
        stored.revoked_at = now
        db.commit()
        raise Unauthorized("refresh token expired")

    user = db.get(User, stored.user_id)
    if not user or not user.is_active:
        stored.revoked_at = now
        db.commit()
        raise Unauthorized("account disabled")

    access, ttl, new_raw, replacement = _issue_tokens(db, user, family_id=stored.family_id)
    stored.revoked_at = now
    stored.replaced_by_id = replacement.id
    db.commit()
    return access, ttl, new_raw


def logout(db: Session, *, user: User, raw_refresh_token: str) -> None:
    now = datetime.now(UTC)
    digest = hash_token(raw_refresh_token)
    stored = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == digest, RefreshToken.user_id == user.id)
    )
    if stored:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == stored.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
    record_audit(db, actor=user, action="auth.logout", entity_type="user", entity_id=user.id)
    db.commit()
