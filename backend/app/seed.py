"""Idempotent development seed script.

Reads seed passwords from environment variables so no credentials ever sit in git:
    WEAVEID_SEED_ADMIN_PASSWORD
    WEAVEID_SEED_WEAVER_PASSWORD
    WEAVEID_SEED_BUYER_PASSWORD
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models.enums import ListingStatus, Role
from app.models.listing import Listing
from app.models.user import User, WeaverProfile


def _require_env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if len(val) < 10:
        raise RuntimeError(f"{name} must be set (>= 10 chars) before running seed")
    return val


def _upsert_user(db: Session, *, email: str, password: str, role: Role, display_name: str) -> User:
    existing = db.scalar(select(User).where(User.email == email.lower()))
    if existing:
        return existing
    u = User(
        email=email.lower(),
        password_hash=hash_password(password),
        role=role.value,
        display_name=display_name,
    )
    db.add(u)
    db.flush()
    return u


def run_seed(db: Session) -> None:
    admin_pw = _require_env("WEAVEID_SEED_ADMIN_PASSWORD")
    weaver_pw = _require_env("WEAVEID_SEED_WEAVER_PASSWORD")
    buyer_pw = _require_env("WEAVEID_SEED_BUYER_PASSWORD")

    _upsert_user(
        db,
        email=os.environ.get("WEAVEID_SEED_ADMIN_EMAIL", "admin@weaveid.example"),
        password=admin_pw,
        role=Role.ADMIN,
        display_name="WeaveID Admin",
    )
    weaver = _upsert_user(
        db,
        email=os.environ.get("WEAVEID_SEED_WEAVER_EMAIL", "weaver@weaveid.example"),
        password=weaver_pw,
        role=Role.WEAVER,
        display_name="Kashi Handloom Collective",
    )
    _upsert_user(
        db,
        email=os.environ.get("WEAVEID_SEED_BUYER_EMAIL", "buyer@weaveid.example"),
        password=buyer_pw,
        role=Role.BUYER,
        display_name="Asha Buyer",
    )

    if not db.get(WeaverProfile, weaver.id):
        db.add(
            WeaverProfile(
                user_id=weaver.id,
                region="Varanasi, Uttar Pradesh",
                craft="Banarasi Kadwa Brocade",
                loom_type="Pit loom",
                bio="Third-generation handloom weaver specialising in pure mulberry silk saris.",
                verified=True,
            )
        )

    has_listing = db.scalar(select(Listing).where(Listing.weaver_id == weaver.id))
    if not has_listing:
        now = datetime.now(UTC)
        db.add(
            Listing(
                weaver_id=weaver.id,
                title="Pure Katan Silk Kadwa Jangla Saree",
                description="Handwoven on a traditional pit loom with real-tested zari border.",
                material="Mulberry Silk",
                weave_type="Kadwa Brocade",
                price_paise=2_850_000,       # ₹28,500
                price_floor_paise=2_500_000, # ₹25,000
                max_discount_bps=1200,
                lead_time_days=28,
                status=ListingStatus.PUBLISHED.value,
                approved_at=now,
                published_at=now,
            )
        )

    db.commit()


def main() -> None:
    with get_session_factory()() as db:
        run_seed(db)
    print("Seed completed.")


if __name__ == "__main__":
    main()
