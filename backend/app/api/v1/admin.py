from __future__ import annotations

import uuid

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.api.deps import AdminUser, DbSession, IdempotencyHeader, PaymentsDep
from app.models.audit import AuditLog
from app.models.commission import Dispute
from app.models.enums import DisputeStatus
from app.schemas.admin import AuditLogOut, DisputeOut, ResolveDisputeRequest
from app.schemas.commission import CommissionOut
from app.schemas.common import ORMResponse
from app.services import idempotency as idem
from app.services.escrow import service as escrow_svc

router = APIRouter(prefix="/admin", tags=["admin"])


class ResolvedDisputeOut(ORMResponse):
    dispute: DisputeOut
    commission: CommissionOut


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    _: AdminUser,
    db: DbSession,
    entity_type: str | None = Query(default=None, max_length=32),
    entity_id: str | None = Query(default=None, max_length=64),
    action: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[AuditLogOut]:
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit).offset(offset)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    rows = db.scalars(stmt).all()
    return [AuditLogOut.model_validate(r) for r in rows]


@router.get("/disputes", response_model=list[DisputeOut])
def list_disputes(
    _: AdminUser,
    db: DbSession,
    status_filter: DisputeStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[DisputeOut]:
    stmt = select(Dispute).order_by(Dispute.created_at.desc()).limit(limit).offset(offset)
    if status_filter:
        stmt = stmt.where(Dispute.status == status_filter.value)
    rows = db.scalars(stmt).all()
    return [DisputeOut.model_validate(r) for r in rows]


@router.post("/disputes/{dispute_id}/resolve", response_model=ResolvedDisputeOut)
def resolve_dispute(
    dispute_id: uuid.UUID,
    body: ResolveDisputeRequest,
    admin: AdminUser,
    db: DbSession,
    provider: PaymentsDep,
    idem_key: IdempotencyHeader = None,
) -> JSONResponse:
    key = idem.validate_key(idem_key)
    endpoint = f"POST:/api/v1/admin/disputes/{dispute_id}/resolve"
    req_hash = idem.fingerprint_request(endpoint, body.model_dump(mode="json"))
    replay = idem.check_replay(db, user_id=admin.id, key=key, endpoint=endpoint, req_hash=req_hash)
    if replay is not None:
        return replay

    c, dispute = escrow_svc.resolve_dispute(
        db,
        admin=admin,
        dispute_id=dispute_id,
        outcome=DisputeStatus(body.outcome),
        resolution_note=body.resolution_note,
        provider=provider,
    )
    out = ResolvedDisputeOut(
        dispute=DisputeOut.model_validate(dispute),
        commission=CommissionOut.model_validate(c),
    ).model_dump(mode="json")
    idem.save_response(db, user_id=admin.id, key=key, endpoint=endpoint, req_hash=req_hash, status_code=200, body=out)
    db.commit()
    return JSONResponse(out)
