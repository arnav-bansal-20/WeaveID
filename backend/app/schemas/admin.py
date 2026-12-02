from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.schemas.common import ORMResponse, StrictRequest


class AuditLogOut(ORMResponse):
    id: int
    actor_id: uuid.UUID | None
    actor_role: str
    action: str
    entity_type: str
    entity_id: str
    from_state: str | None
    to_state: str | None
    meta: dict[str, Any]
    request_id: str | None
    created_at: datetime


class DisputeOut(ORMResponse):
    id: uuid.UUID
    commission_id: uuid.UUID
    opened_by: uuid.UUID
    reason: str
    status: str
    resolved_by: uuid.UUID | None
    resolution_note: str | None
    created_at: datetime
    updated_at: datetime


class ResolveDisputeRequest(StrictRequest):
    outcome: Literal["resolved_release", "resolved_refund"]
    resolution_note: str = Field(min_length=5, max_length=2000)
