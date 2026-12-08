"""Health check router."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.marketplace import CatalogueItem
from app.models.user import BuyerProfile

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, object]:
    db.execute(text("SELECT 1"))
    catalogue_count = db.query(func.count(CatalogueItem.id)).scalar() or 0
    simulated_buyers_count = (
        db.query(func.count(BuyerProfile.id)).filter(BuyerProfile.is_simulated.is_(True)).scalar() or 0
    )
    return {
        "status": "ok",
        "database": "ok",
        "catalogue_count": int(catalogue_count),
        "simulated_buyers_count": int(simulated_buyers_count),
    }
