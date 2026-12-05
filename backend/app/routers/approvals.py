"""Human-in-the-loop approval routes returning structured approval cards."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.ai_approval import ApprovalRequest
from app.models.user import User
from app.schemas.business import ApprovalCardResponse, ApprovalDecisionInput
from app.security.deps import get_current_user
from app.services.approval_engine import decide_approval

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


def _to_card(req: ApprovalRequest) -> ApprovalCardResponse:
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


@router.get("", response_model=list[ApprovalCardResponse])
def list_approvals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApprovalCardResponse]:
    q = db.query(ApprovalRequest)
    if current_user.role.name != "admin":
        q = q.filter(
            or_(
                ApprovalRequest.approving_user_id == current_user.id,
                ApprovalRequest.requesting_user_id == current_user.id,
            )
        )
    rows = q.order_by(ApprovalRequest.id.desc()).all()
    return [_to_card(r) for r in rows]


@router.get("/{approval_id}", response_model=ApprovalCardResponse)
def get_approval(
    approval_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalCardResponse:
    req = db.get(ApprovalRequest, approval_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")
    if (
        current_user.role.name != "admin"
        and current_user.id not in (req.approving_user_id, req.requesting_user_id)
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this approval")
    return _to_card(req)


@router.post("/{approval_id}/approve", response_model=ApprovalCardResponse)
def approve_request(
    approval_id: int,
    payload: ApprovalDecisionInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalCardResponse:
    req = decide_approval(
        db,
        approval_id=approval_id,
        acting_user_id=current_user.id,
        decision="APPROVED",
        reason=payload.reason,
        idempotency_key=payload.idempotency_key,
    )
    return _to_card(req)


@router.post("/{approval_id}/reject", response_model=ApprovalCardResponse)
def reject_request(
    approval_id: int,
    payload: ApprovalDecisionInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalCardResponse:
    req = decide_approval(
        db,
        approval_id=approval_id,
        acting_user_id=current_user.id,
        decision="REJECTED",
        reason=payload.reason,
    )
    return _to_card(req)


@router.post("/{approval_id}/cancel", response_model=ApprovalCardResponse)
def cancel_request(
    approval_id: int,
    payload: ApprovalDecisionInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalCardResponse:
    req = decide_approval(
        db,
        approval_id=approval_id,
        acting_user_id=current_user.id,
        decision="CANCELLED",
        reason=payload.reason,
    )
    return _to_card(req)


@router.post("/{approval_id}/request-changes", response_model=ApprovalCardResponse)
def request_changes(
    approval_id: int,
    payload: ApprovalDecisionInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalCardResponse:
    req = decide_approval(
        db,
        approval_id=approval_id,
        acting_user_id=current_user.id,
        decision="CHANGES_REQUESTED",
        reason=payload.reason,
    )
    return _to_card(req)
