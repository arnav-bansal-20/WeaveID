from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from sqlalchemy import or_, select

from app.api.deps import (
    BuyerUser,
    CurrentUser,
    DbSession,
    EmbedderDep,
    IdempotencyHeader,
    PaymentsDep,
    StorageDep,
    WeaverUser,
)
from app.models.commission import Commission
from app.models.enums import Role
from app.schemas.admin import DisputeOut
from app.schemas.commission import (
    AttachFingerprintRequest,
    CancelCommissionRequest,
    CommissionCreateRequest,
    CommissionOut,
    OpenDisputeRequest,
    SubmitProgressRequest,
    VerifyDeliveryRequest,
)
from app.schemas.common import ORMResponse
from app.services import idempotency as idem
from app.services.escrow import service as escrow_svc

router = APIRouter(prefix="/commissions", tags=["commissions"])


class DisputeOpenedOut(ORMResponse):
    commission: CommissionOut
    dispute: DisputeOut


def _serialize_commission(c: Commission) -> dict[str, Any]:
    return CommissionOut.model_validate(c).model_dump(mode="json")


@router.get("", response_model=list[CommissionOut])
def list_my_commissions(user: CurrentUser, db: DbSession) -> list[CommissionOut]:
    stmt = select(Commission).order_by(Commission.created_at.desc())
    if user.role != Role.ADMIN.value:
        stmt = stmt.where(or_(Commission.buyer_id == user.id, Commission.weaver_id == user.id))
    rows = db.scalars(stmt).all()
    return [CommissionOut.model_validate(r) for r in rows]


@router.post("", response_model=CommissionOut, status_code=status.HTTP_201_CREATED)
def create_commission(
    body: CommissionCreateRequest,
    buyer: BuyerUser,
    db: DbSession,
    idem_key: IdempotencyHeader = None,
) -> JSONResponse:
    key = idem.validate_key(idem_key)
    endpoint = "POST:/api/v1/commissions"
    req_hash = idem.fingerprint_request(endpoint, body.model_dump(mode="json"))
    replay = idem.check_replay(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash)
    if replay is not None:
        return replay

    c = escrow_svc.create_commission_from_listing(db, buyer=buyer, listing_id=body.listing_id, notes=body.notes)
    out = _serialize_commission(c)
    idem.save_response(
        db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash, status_code=201, body=out
    )
    db.commit()
    return JSONResponse(out, status_code=status.HTTP_201_CREATED)


@router.get("/{commission_id}", response_model=CommissionOut)
def get_commission(commission_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CommissionOut:
    c = escrow_svc.get_commission_for_party(db, commission_id, user)
    return CommissionOut.model_validate(c)


@router.post("/{commission_id}/attach-fingerprint", response_model=CommissionOut)
def attach_fingerprint(
    commission_id: uuid.UUID, body: AttachFingerprintRequest, weaver: WeaverUser, db: DbSession
) -> CommissionOut:
    c = escrow_svc.attach_fingerprint(
        db, weaver=weaver, commission_id=commission_id, fingerprint_id=body.fingerprint_id
    )
    return CommissionOut.model_validate(c)


@router.post("/{commission_id}/fund", response_model=CommissionOut)
def fund_commission(
    commission_id: uuid.UUID,
    buyer: BuyerUser,
    db: DbSession,
    provider: PaymentsDep,
    idem_key: IdempotencyHeader = None,
) -> JSONResponse:
    key = idem.validate_key(idem_key)
    endpoint = f"POST:/api/v1/commissions/{commission_id}/fund"
    req_hash = idem.fingerprint_request(endpoint, {})
    replay = idem.check_replay(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash)
    if replay is not None:
        return replay

    c = escrow_svc.fund_commission(db, buyer=buyer, commission_id=commission_id, provider=provider)
    out = _serialize_commission(c)
    idem.save_response(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash, status_code=200, body=out)
    db.commit()
    return JSONResponse(out)


@router.post("/{commission_id}/release-yarn", response_model=CommissionOut)
def release_yarn(
    commission_id: uuid.UUID,
    buyer: BuyerUser,
    db: DbSession,
    provider: PaymentsDep,
    idem_key: IdempotencyHeader = None,
) -> JSONResponse:
    key = idem.validate_key(idem_key)
    endpoint = f"POST:/api/v1/commissions/{commission_id}/release-yarn"
    req_hash = idem.fingerprint_request(endpoint, {})
    replay = idem.check_replay(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash)
    if replay is not None:
        return replay

    c = escrow_svc.release_yarn_tranche(db, buyer=buyer, commission_id=commission_id, provider=provider)
    out = _serialize_commission(c)
    idem.save_response(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash, status_code=200, body=out)
    db.commit()
    return JSONResponse(out)


@router.post("/{commission_id}/progress", response_model=CommissionOut)
def submit_progress(
    commission_id: uuid.UUID, body: SubmitProgressRequest, weaver: WeaverUser, db: DbSession
) -> CommissionOut:
    c = escrow_svc.submit_progress(db, weaver=weaver, commission_id=commission_id, image_id=body.progress_image_id)
    return CommissionOut.model_validate(c)


@router.post("/{commission_id}/verify-delivery", response_model=CommissionOut)
def verify_delivery(
    commission_id: uuid.UUID,
    body: VerifyDeliveryRequest,
    buyer: BuyerUser,
    db: DbSession,
    storage: StorageDep,
    embedder: EmbedderDep,
    idem_key: IdempotencyHeader = None,
) -> JSONResponse:
    key = idem.validate_key(idem_key)
    endpoint = f"POST:/api/v1/commissions/{commission_id}/verify-delivery"
    req_hash = idem.fingerprint_request(endpoint, body.model_dump(mode="json"))
    replay = idem.check_replay(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash)
    if replay is not None:
        return replay

    c = escrow_svc.verify_delivery(
        db,
        buyer=buyer,
        commission_id=commission_id,
        delivery_image_id=body.delivery_image_id,
        storage=storage,
        embedder=embedder,
    )
    out = _serialize_commission(c)
    idem.save_response(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash, status_code=200, body=out)
    db.commit()
    return JSONResponse(out)


@router.post("/{commission_id}/release-final", response_model=CommissionOut)
def release_final(
    commission_id: uuid.UUID,
    buyer: BuyerUser,
    db: DbSession,
    provider: PaymentsDep,
    idem_key: IdempotencyHeader = None,
) -> JSONResponse:
    key = idem.validate_key(idem_key)
    endpoint = f"POST:/api/v1/commissions/{commission_id}/release-final"
    req_hash = idem.fingerprint_request(endpoint, {})
    replay = idem.check_replay(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash)
    if replay is not None:
        return replay

    c = escrow_svc.release_final(db, buyer=buyer, commission_id=commission_id, provider=provider)
    out = _serialize_commission(c)
    idem.save_response(db, user_id=buyer.id, key=key, endpoint=endpoint, req_hash=req_hash, status_code=200, body=out)
    db.commit()
    return JSONResponse(out)


@router.post("/{commission_id}/cancel", response_model=CommissionOut)
def cancel_commission(
    commission_id: uuid.UUID,
    body: CancelCommissionRequest,
    user: CurrentUser,
    db: DbSession,
    provider: PaymentsDep,
    idem_key: IdempotencyHeader = None,
) -> JSONResponse:
    key = idem.validate_key(idem_key)
    endpoint = f"POST:/api/v1/commissions/{commission_id}/cancel"
    req_hash = idem.fingerprint_request(endpoint, body.model_dump(mode="json"))
    replay = idem.check_replay(db, user_id=user.id, key=key, endpoint=endpoint, req_hash=req_hash)
    if replay is not None:
        return replay

    c = escrow_svc.cancel_commission(db, actor=user, commission_id=commission_id, reason=body.reason, provider=provider)
    out = _serialize_commission(c)
    idem.save_response(db, user_id=user.id, key=key, endpoint=endpoint, req_hash=req_hash, status_code=200, body=out)
    db.commit()
    return JSONResponse(out)


@router.post("/{commission_id}/dispute", response_model=DisputeOpenedOut, status_code=status.HTTP_201_CREATED)
def open_dispute(
    commission_id: uuid.UUID, body: OpenDisputeRequest, user: CurrentUser, db: DbSession
) -> DisputeOpenedOut:
    c, dispute = escrow_svc.open_dispute(db, actor=user, commission_id=commission_id, reason=body.reason)
    return DisputeOpenedOut(
        commission=CommissionOut.model_validate(c),
        dispute=DisputeOut.model_validate(dispute),
    )
