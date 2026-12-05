"""Simulated milestone-based escrow, evidence, approval-gated release, ledger, and earnings routes."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database import get_db
from app.models.escrow import (
    Dispute,
    EscrowAccount,
    EscrowMilestone,
    MilestoneEvidence,
    TransactionEvent,
)
from app.models.marketplace import Order
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.schemas.business import ApprovalCardResponse
from app.schemas.escrow import (
    ArtisanEarningsResponse,
    BuyerTransactionsResponse,
    EscrowAccountResponse,
    EscrowCreateRequest,
    EscrowFundRequest,
    EscrowMilestoneResponse,
    EscrowRefundRequest,
    EscrowSummaryResponse,
    LedgerIntegrityResponse,
    MilestoneEvidenceResponse,
    MilestoneReleaseRequest,
    MilestoneRequestApprovalRequest,
    MilestoneReviewRequest,
    MilestoneSubmitRequest,
    ReconciliationResponse,
    TransactionEventResponse,
)
from app.security.deps import get_current_user
from app.services.escrow_service import (
    create_escrow_for_order,
    execute_milestone_release,
    fund_escrow_simulated,
    refund_escrow_simulated,
    request_milestone_release_approval,
    review_milestone_evidence,
    save_milestone_evidence,
    submit_milestone_for_review,
)
from app.services.ledger_service import reconcile_escrow_account, verify_ledger_integrity

router = APIRouter(tags=["escrow"])


def _milestone_to_schema(m: EscrowMilestone) -> EscrowMilestoneResponse:
    return EscrowMilestoneResponse(
        id=m.id,
        escrow_account_id=m.escrow_account_id,
        order_id=m.order_id,
        milestone_name=m.milestone_name,
        milestone_type=m.milestone_type,
        sequence_order=m.sequence_order,
        percentage_allocation=m.percentage_allocation,
        amount_paise=m.amount_paise,
        required_evidence_type=m.required_evidence_type,
        evidence_submission_status=m.evidence_submission_status,
        verification_status=m.verification_status,
        approval_request_id=m.approval_request_id,
        release_status=m.release_status,
        status=m.status,
        evidence_ref=m.evidence_ref,
        decision_reason=m.decision_reason,
        submitted_at=m.submitted_at,
        approved_at=m.approved_at,
        completed_at=m.completed_at,
        created_at=m.created_at,
    )


def _escrow_to_schema(e: EscrowAccount) -> EscrowAccountResponse:
    sorted_m = sorted(e.milestones, key=lambda x: x.sequence_order)
    return EscrowAccountResponse(
        id=e.id,
        order_id=e.order_id,
        artisan_id=e.artisan_id,
        buyer_profile_id=e.buyer_profile_id,
        total_order_amount_paise=e.total_order_amount_paise,
        commission_rate_bps=e.commission_rate_bps,
        platform_commission_paise=e.platform_commission_paise,
        artisan_entitlement_paise=e.artisan_entitlement_paise,
        total_funded_paise=e.total_funded_paise,
        total_held_paise=e.total_held_paise,
        remaining_balance_paise=e.remaining_balance_paise,
        released_paise=e.released_paise,
        total_released_artisan_paise=e.total_released_artisan_paise,
        total_commission_released_paise=e.total_commission_released_paise,
        total_refunded_paise=e.total_refunded_paise,
        currency=e.currency,
        status=e.status,
        is_simulated=e.is_simulated,
        created_at=e.created_at,
        funded_at=e.funded_at,
        completed_at=e.completed_at,
        updated_at=e.updated_at,
        milestones=[_milestone_to_schema(m) for m in sorted_m],
    )


def _event_to_schema(ev: TransactionEvent) -> TransactionEventResponse:
    return TransactionEventResponse(
        id=ev.id,
        escrow_account_id=ev.escrow_account_id,
        order_id=ev.order_id,
        event_sequence=ev.event_sequence,
        event_type=ev.event_type,
        actor_user_id=ev.actor_user_id,
        actor_role=ev.actor_role,
        amount_paise=ev.amount_paise,
        currency=ev.currency,
        previous_balance_paise=ev.previous_balance_paise,
        new_balance_paise=ev.new_balance_paise,
        related_approval_id=ev.related_approval_id,
        related_milestone_id=ev.related_milestone_id,
        idempotency_key=ev.idempotency_key,
        is_simulated=ev.is_simulated,
        payload_summary=ev.payload_summary,
        previous_event_hash=ev.previous_event_hash,
        current_event_hash=ev.current_event_hash,
        created_at=ev.created_at,
    )


def _evidence_to_schema(ev: MilestoneEvidence) -> MilestoneEvidenceResponse:
    return MilestoneEvidenceResponse(
        id=ev.id,
        milestone_id=ev.milestone_id,
        submitted_by_user_id=ev.submitted_by_user_id,
        evidence_type=ev.evidence_type,
        file_path=ev.file_path,
        file_hash=ev.file_hash,
        description=ev.description,
        submitted_at=ev.submitted_at,
        review_status=ev.review_status,
        reviewer_id=ev.reviewer_id,
        reviewed_at=ev.reviewed_at,
        review_comments=ev.review_comments,
    )


def _authorize_order_participant(db: Session, user: User, order: Order) -> str:
    if user.role.name == "admin":
        return "admin"
    art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == user.id).first()
    if art is not None and order.artisan_id == art.id:
        return "artisan"
    bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
    if bp is not None and order.buyer_profile_id == bp.id:
        return "buyer"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this order/escrow")


def _get_escrow_or_404(db: Session, escrow_id: int) -> EscrowAccount:
    esc = (
        db.query(EscrowAccount)
        .options(joinedload(EscrowAccount.milestones))
        .filter(EscrowAccount.id == escrow_id)
        .first()
    )
    if esc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Escrow account not found")
    return esc


def _get_milestone_or_404(db: Session, escrow_id: int, milestone_id: int) -> EscrowMilestone:
    m = (
        db.query(EscrowMilestone)
        .filter(EscrowMilestone.id == milestone_id, EscrowMilestone.escrow_account_id == escrow_id)
        .first()
    )
    if m is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Escrow milestone not found")
    return m


@router.post("/api/orders/{order_id}/escrow", response_model=EscrowAccountResponse, status_code=status.HTTP_201_CREATED)
def create_order_escrow(
    order_id: int,
    payload: EscrowCreateRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowAccountResponse:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    specs = [item.model_dump() for item in payload.milestones] if (payload and payload.milestones) else None
    escrow = create_escrow_for_order(db, order=order, actor_user=current_user, milestone_specs=specs)
    return _escrow_to_schema(_get_escrow_or_404(db, escrow.id))


@router.get("/api/orders/{order_id}/escrow", response_model=EscrowAccountResponse)
def get_order_escrow(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowAccountResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    esc = (
        db.query(EscrowAccount)
        .options(joinedload(EscrowAccount.milestones))
        .filter(EscrowAccount.order_id == order_id)
        .first()
    )
    if esc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Escrow account not found for order")
    return _escrow_to_schema(esc)


@router.post("/api/escrow/{escrow_id}/fund", response_model=EscrowAccountResponse)
def fund_escrow(
    escrow_id: int,
    payload: EscrowFundRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowAccountResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    updated = fund_escrow_simulated(
        db,
        escrow=esc,
        actor_user=current_user,
        expected_amount_paise=payload.expected_amount_paise,
        buyer_confirmed=payload.buyer_confirmed,
        idempotency_key=payload.idempotency_key,
    )
    return _escrow_to_schema(_get_escrow_or_404(db, updated.id))


@router.get("/api/escrow", response_model=list[EscrowAccountResponse])
def list_escrows(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EscrowAccountResponse]:
    q = db.query(EscrowAccount).options(joinedload(EscrowAccount.milestones))
    if current_user.role.name == "admin":
        pass
    elif current_user.role.name == "artisan":
        art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if art is None:
            return []
        q = q.filter(EscrowAccount.artisan_id == art.id)
    elif current_user.role.name == "buyer":
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if bp is None:
            return []
        q = q.filter(EscrowAccount.buyer_profile_id == bp.id)
    else:
        return []
    return [_escrow_to_schema(e) for e in q.order_by(EscrowAccount.id.desc()).all()]


@router.get("/api/escrow/{escrow_id}", response_model=EscrowAccountResponse)
def get_escrow_detail(
    escrow_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowAccountResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    return _escrow_to_schema(esc)


@router.get("/api/escrow/{escrow_id}/milestones", response_model=list[EscrowMilestoneResponse])
def list_escrow_milestones(
    escrow_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EscrowMilestoneResponse]:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    return [_milestone_to_schema(m) for m in sorted(esc.milestones, key=lambda x: x.sequence_order)]


@router.get("/api/escrow/{escrow_id}/summary", response_model=EscrowSummaryResponse)
def get_escrow_summary(
    escrow_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowSummaryResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    sorted_m = sorted(esc.milestones, key=lambda x: x.sequence_order)
    released_count = sum(1 for m in sorted_m if m.release_status == "RELEASED")
    next_m = next((m for m in sorted_m if m.release_status == "UNRELEASED"), None)
    event_count = db.query(TransactionEvent).filter(TransactionEvent.escrow_account_id == esc.id).count()
    open_disputes = (
        db.query(Dispute)
        .filter(Dispute.escrow_account_id == esc.id, Dispute.status == "OPEN")
        .count()
    )
    return EscrowSummaryResponse(
        escrow=_escrow_to_schema(esc),
        released_milestones=released_count,
        total_milestones=len(sorted_m),
        next_milestone_id=next_m.id if next_m else None,
        next_milestone_name=next_m.milestone_name if next_m else None,
        next_milestone_amount_paise=next_m.amount_paise if next_m else None,
        event_count=event_count,
        open_dispute_count=open_disputes,
        is_simulated=esc.is_simulated,
    )


@router.get("/api/escrow/{escrow_id}/ledger", response_model=list[TransactionEventResponse])
def get_escrow_ledger(
    escrow_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TransactionEventResponse]:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    events = (
        db.query(TransactionEvent)
        .filter(TransactionEvent.escrow_account_id == esc.id)
        .order_by(TransactionEvent.event_sequence.asc())
        .all()
    )
    return [_event_to_schema(ev) for ev in events]


@router.get("/api/escrow/{escrow_id}/reconciliation", response_model=ReconciliationResponse)
def get_escrow_reconciliation(
    escrow_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReconciliationResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    return ReconciliationResponse(**reconcile_escrow_account(db, esc))


@router.get("/api/escrow/{escrow_id}/integrity", response_model=LedgerIntegrityResponse)
def get_escrow_integrity(
    escrow_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LedgerIntegrityResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    res = verify_ledger_integrity(db, esc.id)
    return LedgerIntegrityResponse(**res)


@router.post(
    "/api/escrow/{escrow_id}/milestones/{milestone_id}/evidence",
    response_model=MilestoneEvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_milestone_evidence(
    escrow_id: int,
    milestone_id: int,
    evidence_type: str = Form(...),
    description: str = Form(""),
    file: UploadFile | None = File(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MilestoneEvidenceResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    actor_kind = _authorize_order_participant(db, current_user, order)
    if actor_kind not in ("artisan", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only artisan or admin may upload milestone evidence")
    m = _get_milestone_or_404(db, escrow_id, milestone_id)
    ev = await save_milestone_evidence(
        db,
        escrow=esc,
        milestone=m,
        actor_user=current_user,
        evidence_type=evidence_type,
        description=description,
        upload=file,
        evidence_dir=settings.escrow_evidence_dir,
        max_bytes=settings.max_image_upload_bytes,
    )
    return _evidence_to_schema(ev)


@router.get(
    "/api/escrow/{escrow_id}/milestones/{milestone_id}/evidence",
    response_model=list[MilestoneEvidenceResponse],
)
def list_milestone_evidence(
    escrow_id: int,
    milestone_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MilestoneEvidenceResponse]:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    _get_milestone_or_404(db, escrow_id, milestone_id)
    evs = (
        db.query(MilestoneEvidence)
        .filter(MilestoneEvidence.milestone_id == milestone_id)
        .order_by(MilestoneEvidence.id.asc())
        .all()
    )
    return [_evidence_to_schema(e) for e in evs]


@router.get("/api/escrow/{escrow_id}/milestones/{milestone_id}/evidence/{evidence_id}/file")
def download_milestone_evidence_file(
    escrow_id: int,
    milestone_id: int,
    evidence_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    ev = (
        db.query(MilestoneEvidence)
        .filter(MilestoneEvidence.id == evidence_id, MilestoneEvidence.milestone_id == milestone_id)
        .first()
    )
    if ev is None or not ev.file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file not found")
    full_path = (settings.storage_dir / Path(ev.file_path)).resolve()
    if not str(full_path).startswith(str(settings.storage_dir.resolve())) or not full_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file missing on disk")
    return FileResponse(full_path)


@router.post(
    "/api/escrow/{escrow_id}/milestones/{milestone_id}/submit",
    response_model=EscrowMilestoneResponse,
)
def submit_milestone(
    escrow_id: int,
    milestone_id: int,
    payload: MilestoneSubmitRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowMilestoneResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    actor_kind = _authorize_order_participant(db, current_user, order)
    if actor_kind not in ("artisan", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only artisan or admin may submit milestones")
    m = _get_milestone_or_404(db, escrow_id, milestone_id)
    updated = submit_milestone_for_review(
        db,
        escrow=esc,
        milestone=m,
        actor_user=current_user,
        note=payload.note if payload else "",
    )
    return _milestone_to_schema(updated)


@router.post(
    "/api/escrow/{escrow_id}/milestones/{milestone_id}/review",
    response_model=EscrowMilestoneResponse,
)
def review_milestone(
    escrow_id: int,
    milestone_id: int,
    payload: MilestoneReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowMilestoneResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    actor_kind = _authorize_order_participant(db, current_user, order)
    if actor_kind not in ("buyer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the buyer or platform administrator may review milestone evidence",
        )
    m = _get_milestone_or_404(db, escrow_id, milestone_id)
    updated = review_milestone_evidence(
        db,
        escrow=esc,
        milestone=m,
        reviewer=current_user,
        approved=payload.approved,
        comments=payload.comments,
    )
    return _milestone_to_schema(updated)


@router.post(
    "/api/escrow/{escrow_id}/milestones/{milestone_id}/request-approval",
    response_model=ApprovalCardResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_milestone_approval(
    escrow_id: int,
    milestone_id: int,
    payload: MilestoneRequestApprovalRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalCardResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    m = _get_milestone_or_404(db, escrow_id, milestone_id)
    req = request_milestone_release_approval(
        db,
        escrow=esc,
        milestone=m,
        requesting_user=current_user,
        designated_approver_user_id=payload.designated_approver_user_id if payload else None,
        expires_hours=payload.expires_hours if payload else 24,
    )
    return ApprovalCardResponse(
        approval_id=req.id,
        approval_type=req.proposed_action,
        requesting_user_id=req.requesting_user_id,
        approving_user_id=req.approving_user_id,
        product_id=req.product_id,
        buyer_profile_id=req.buyer_profile_id,
        negotiation_id=req.negotiation_id,
        offer_id=req.offer_id,
        proposed_quantity=req.quantity,
        proposed_unit_price_paise=req.unit_price_paise,
        proposed_total_value_paise=req.total_value_paise,
        conditions=req.conditions,
        summary=req.summary,
        status=req.status,
        record_version_hash=req.record_version_hash,
        decision_reason=req.decision_reason,
        execution_result=req.execution_result,
        created_at=req.created_at,
        expires_at=req.expires_at,
        decided_at=req.decided_at,
        executed_at=req.executed_at,
    )


@router.post(
    "/api/escrow/{escrow_id}/milestones/{milestone_id}/release",
    response_model=EscrowAccountResponse,
)
def release_milestone_payment(
    escrow_id: int,
    milestone_id: int,
    payload: MilestoneReleaseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowAccountResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    order = db.get(Order, esc.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    m = _get_milestone_or_404(db, escrow_id, milestone_id)
    updated = execute_milestone_release(
        db,
        escrow=esc,
        milestone=m,
        acting_user=current_user,
        idempotency_key=payload.idempotency_key,
    )
    return _escrow_to_schema(_get_escrow_or_404(db, updated.id))


@router.post("/api/escrow/{escrow_id}/refund", response_model=EscrowAccountResponse)
def refund_escrow(
    escrow_id: int,
    payload: EscrowRefundRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscrowAccountResponse:
    esc = _get_escrow_or_404(db, escrow_id)
    updated = refund_escrow_simulated(
        db,
        escrow=esc,
        actor_user=current_user,
        reason=payload.reason,
        refund_amount_paise=payload.refund_amount_paise,
    )
    return _escrow_to_schema(_get_escrow_or_404(db, updated.id))


@router.get("/api/artisans/me/earnings", response_model=ArtisanEarningsResponse)
def get_artisan_earnings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ArtisanEarningsResponse:
    art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
    if art is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Artisan profile required")
    escrows = (
        db.query(EscrowAccount)
        .options(joinedload(EscrowAccount.milestones))
        .filter(EscrowAccount.artisan_id == art.id)
        .order_by(EscrowAccount.id.desc())
        .all()
    )
    return ArtisanEarningsResponse(
        artisan_id=art.id,
        total_orders_with_escrow=len(escrows),
        total_gross_order_value_paise=sum(e.total_order_amount_paise for e in escrows),
        total_commission_paise=sum(e.platform_commission_paise for e in escrows),
        total_entitlement_paise=sum(e.artisan_entitlement_paise for e in escrows),
        total_released_paise=sum(e.total_released_artisan_paise for e in escrows),
        total_pending_held_paise=sum(e.remaining_balance_paise for e in escrows),
        total_refunded_paise=sum(e.total_refunded_paise for e in escrows),
        escrows=[_escrow_to_schema(e) for e in escrows],
        is_simulated=True,
    )


@router.get("/api/buyers/me/transactions", response_model=BuyerTransactionsResponse)
def get_buyer_transactions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BuyerTransactionsResponse:
    bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
    if bp is None and current_user.role.name != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Buyer profile required")

    q = db.query(EscrowAccount).options(joinedload(EscrowAccount.milestones))
    if bp is not None:
        q = q.filter(EscrowAccount.buyer_profile_id == bp.id)
    escrows = q.order_by(EscrowAccount.id.desc()).all()
    esc_ids = [e.id for e in escrows]
    recent_events: list[TransactionEvent] = []
    if esc_ids:
        recent_events = (
            db.query(TransactionEvent)
            .filter(TransactionEvent.escrow_account_id.in_(esc_ids))
            .order_by(TransactionEvent.id.desc())
            .limit(50)
            .all()
        )
    return BuyerTransactionsResponse(
        buyer_profile_id=bp.id if bp else None,
        total_escrows=len(escrows),
        total_funded_paise=sum(e.total_funded_paise for e in escrows),
        total_held_paise=sum(e.remaining_balance_paise for e in escrows),
        total_released_artisan_paise=sum(e.total_released_artisan_paise for e in escrows),
        total_commission_released_paise=sum(e.total_commission_released_paise for e in escrows),
        total_refunded_paise=sum(e.total_refunded_paise for e in escrows),
        escrows=[_escrow_to_schema(e) for e in escrows],
        recent_events=[_event_to_schema(ev) for ev in recent_events],
        is_simulated=True,
    )
