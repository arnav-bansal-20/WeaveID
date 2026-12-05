"""Local user notification routes for dispute freezes, milestone events, and deliveries."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.escrow import LocalNotification
from app.models.user import User
from app.security.deps import get_current_user

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    related_order_id: int | None
    related_escrow_id: int | None
    is_read: bool
    created_at: datetime


@router.get("", response_model=list[NotificationResponse])
def list_my_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationResponse]:
    q = db.query(LocalNotification).filter(LocalNotification.user_id == current_user.id)
    if unread_only:
        q = q.filter(LocalNotification.is_read.is_(False))
    rows = q.order_by(LocalNotification.id.desc()).limit(100).all()
    return [
        NotificationResponse(
            id=r.id,
            user_id=r.user_id,
            title=r.title,
            message=r.message,
            related_order_id=r.related_order_id,
            related_escrow_id=r.related_escrow_id,
            is_read=r.is_read,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    notif = db.get(LocalNotification, notification_id)
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if notif.user_id != current_user.id and current_user.role.name != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this notification")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return NotificationResponse(
        id=notif.id,
        user_id=notif.user_id,
        title=notif.title,
        message=notif.message,
        related_order_id=notif.related_order_id,
        related_escrow_id=notif.related_escrow_id,
        is_read=notif.is_read,
        created_at=notif.created_at,
    )
