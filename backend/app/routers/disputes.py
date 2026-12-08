"""Dispute freezing, evidence submission, and authorized resolution routes."""

from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database import get_db
from app.models.escrow import Dispute, DisputeEvidence, EscrowAccount
from app.models.marketplace import Order
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.schemas.escrow import (
    DisputeCreateRequest,
    DisputeEvidenceResponse,
    DisputeResolveRequest,
    DisputeResponse,
)
from app.security.deps import get_current_user
from app.services.dispute_service import open_dispute_and_freeze, resolve_dispute
from app.services.ledger_service import append_ledger_event

router = APIRouter(tags=["disputes"])

ALLOWED_DISPUTE_EVIDENCE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".txt"}


def _authorize_order_participant(db: Session, user: User, order: Order) -> str:
    if user.role.name == "admin":
        return "admin"
    art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == user.id).first()
    if art is not None and order.artisan_id == art.id:
        return "artisan"
    bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
    if bp is not None and order.buyer_profile_id == bp.id:
        return "buyer"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this dispute")


def _dispute_to_schema(d: Dispute) -> DisputeResponse:
    return DisputeResponse(
        id=d.id,
        order_id=d.order_id,
        escrow_account_id=d.escrow_account_id,
        raised_by_user_id=d.raised_by_user_id,
        reason=d.reason,
        description=d.description,
        status=d.status,
        assigned_reviewer_id=d.assigned_reviewer_id,
        resolution_outcome=d.resolution_outcome,
        resolution_notes=d.resolution_notes,
        approval_request_id=d.approval_request_id,
        created_at=d.created_at,
        resolved_at=d.resolved_at,
        evidences=[
            DisputeEvidenceResponse(
                id=ev.id,
                dispute_id=ev.dispute_id,
                submitted_by_user_id=ev.submitted_by_user_id,
                description=ev.description,
                file_path=ev.file_path,
                file_hash=ev.file_hash,
                created_at=ev.created_at,
            )
            for ev in sorted(d.evidences, key=lambda x: x.id)
        ],
    )


@router.post("/api/orders/{order_id}/disputes", response_model=DisputeResponse, status_code=status.HTTP_201_CREATED)
def create_dispute(
    order_id: int,
    payload: DisputeCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DisputeResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    escrow = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    if escrow is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Escrow account not found for order")
    dispute = open_dispute_and_freeze(
        db,
        order=order,
        escrow=escrow,
        raised_by=current_user,
        reason=payload.reason,
        description=payload.description,
    )
    loaded = db.query(Dispute).options(joinedload(Dispute.evidences)).filter(Dispute.id == dispute.id).first()
    return _dispute_to_schema(loaded)


@router.get("/api/disputes", response_model=list[DisputeResponse])
def list_disputes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DisputeResponse]:
    q = db.query(Dispute).options(joinedload(Dispute.evidences))
    if current_user.role.name == "admin":
        pass
    elif current_user.role.name == "artisan":
        art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if art is None:
            return []
        q = q.join(Order, Order.id == Dispute.order_id).filter(Order.artisan_id == art.id)
    elif current_user.role.name == "buyer":
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if bp is None:
            return []
        q = q.join(Order, Order.id == Dispute.order_id).filter(Order.buyer_profile_id == bp.id)
    else:
        return []
    return [_dispute_to_schema(d) for d in q.order_by(Dispute.id.desc()).all()]


@router.get("/api/disputes/{dispute_id}", response_model=DisputeResponse)
def get_dispute_detail(
    dispute_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DisputeResponse:
    dispute = db.query(Dispute).options(joinedload(Dispute.evidences)).filter(Dispute.id == dispute_id).first()
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    order = db.get(Order, dispute.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    return _dispute_to_schema(dispute)


@router.post("/api/disputes/{dispute_id}/evidence", response_model=DisputeEvidenceResponse, status_code=status.HTTP_201_CREATED)
async def add_dispute_evidence(
    dispute_id: int,
    description: str = Form(...),
    file: UploadFile | None = File(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DisputeEvidenceResponse:
    dispute = db.get(Dispute, dispute_id)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    if dispute.status != "OPEN":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot submit evidence for resolved dispute")
    order = db.get(Order, dispute.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)

    rel_path: str | None = None
    file_hash: str | None = None
    max_bytes = settings.max_image_upload_bytes
    if file is not None and file.filename:
        raw_name = Path(file.filename).name
        ext = Path(raw_name).suffix.lower()
        if ext not in ALLOWED_DISPUTE_EVIDENCE_EXT:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported extension '{ext}'")
        payload = await file.read(max_bytes + 1)
        if not payload or len(payload) > max_bytes:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File empty or exceeds size limit")
        if ext in {".jpg", ".jpeg", ".png", ".webp"}:
            try:
                with Image.open(io.BytesIO(payload)) as im:
                    im.verify()
            except (UnidentifiedImageError, OSError) as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid evidence image") from exc
        file_hash = hashlib.sha256(payload).hexdigest()
        target_dir = (settings.escrow_evidence_dir / "disputes" / str(dispute.id)).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"disp_{dispute.id}_{uuid.uuid4().hex[:12]}{ext}"
        (target_dir / safe_name).write_bytes(payload)
        rel_path = f"escrow_evidence/disputes/{dispute.id}/{safe_name}"

    ev = DisputeEvidence(
        dispute_id=dispute.id,
        submitted_by_user_id=current_user.id,
        description=description.strip(),
        file_path=rel_path,
        file_hash=file_hash,
    )
    db.add(ev)
    escrow = db.get(EscrowAccount, dispute.escrow_account_id)
    if escrow is not None:
        append_ledger_event(
            db,
            escrow=escrow,
            event_type="DISPUTE_EVIDENCE_SUBMITTED",
            actor_user_id=current_user.id,
            actor_role=current_user.role.name,
            amount_paise=0,
            previous_balance_paise=escrow.remaining_balance_paise,
            new_balance_paise=escrow.remaining_balance_paise,
            payload={"dispute_id": dispute.id, "file_hash": file_hash},
        )
    db.commit()
    db.refresh(ev)
    return DisputeEvidenceResponse(
        id=ev.id,
        dispute_id=ev.dispute_id,
        submitted_by_user_id=ev.submitted_by_user_id,
        description=ev.description,
        file_path=ev.file_path,
        file_hash=ev.file_hash,
        created_at=ev.created_at,
    )


@router.post("/api/disputes/{dispute_id}/resolve", response_model=DisputeResponse)
def resolve_order_dispute(
    dispute_id: int,
    payload: DisputeResolveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DisputeResponse:
    dispute = db.get(Dispute, dispute_id)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    resolved = resolve_dispute(
        db,
        dispute=dispute,
        resolver=current_user,
        outcome=payload.outcome,
        notes=payload.notes,
        refund_to_buyer_paise=payload.refund_to_buyer_paise,
        release_to_artisan_paise=payload.release_to_artisan_paise,
        commission_paise=payload.commission_paise,
    )
    loaded = db.query(Dispute).options(joinedload(Dispute.evidences)).filter(Dispute.id == resolved.id).first()
    return _dispute_to_schema(loaded)
