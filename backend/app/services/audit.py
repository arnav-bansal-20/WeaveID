"""Append-only audit trail writer. Always called inside the caller's DB transaction."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import redact, request_id_var
from app.models.audit import AuditLog
from app.models.user import User


def record_audit(
    db: Session,
    *,
    actor: User | None,
    actor_role: str | None = None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | str,
    from_state: str | None = None,
    to_state: str | None = None,
    meta: dict[str, Any] | None = None,
) -> AuditLog:
    row = AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=actor_role or (actor.role if actor else "system"),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        from_state=from_state,
        to_state=to_state,
        meta=redact(meta or {}),
        request_id=request_id_var.get(),
    )
    db.add(row)
    return row
