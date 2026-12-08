"""Pydantic schemas for Phase 5 simulated milestone-based escrow, delivery verification, ledger, and disputes."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MilestoneConfigItem(BaseModel):
    milestone_name: str = Field(min_length=2, max_length=120)
    milestone_type: str = Field(min_length=2, max_length=48)
    percentage: int = Field(ge=1, le=98)
    required_evidence_type: str = Field(default="production_notes", min_length=2, max_length=80)


class EscrowCreateRequest(BaseModel):
    milestones: list[MilestoneConfigItem] | None = None


class EscrowFundRequest(BaseModel):
    expected_amount_paise: int = Field(gt=0)
    buyer_confirmed: bool = True
    idempotency_key: str = Field(min_length=4, max_length=80)


class MilestoneEvidenceResponse(BaseModel):
    id: int
    milestone_id: int
    submitted_by_user_id: int
    evidence_type: str
    file_path: str | None
    file_hash: str | None
    description: str
    submitted_at: datetime
    review_status: str
    reviewer_id: int | None
    reviewed_at: datetime | None
    review_comments: str


class MilestoneSubmitRequest(BaseModel):
    note: str = Field(default="", max_length=1000)


class MilestoneReviewRequest(BaseModel):
    approved: bool
    comments: str = Field(default="", max_length=1000)


class MilestoneRequestApprovalRequest(BaseModel):
    designated_approver_user_id: int | None = None
    expires_hours: int = Field(default=24, ge=1, le=168)


class MilestoneReleaseRequest(BaseModel):
    idempotency_key: str = Field(min_length=4, max_length=80)


class EscrowRefundRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)
    refund_amount_paise: int | None = Field(default=None, gt=0)


class EscrowMilestoneResponse(BaseModel):
    id: int
    escrow_account_id: int
    order_id: int | None
    milestone_name: str
    milestone_type: str
    sequence_order: int
    percentage_allocation: int
    amount_paise: int
    required_evidence_type: str
    evidence_submission_status: str
    verification_status: str
    approval_request_id: int | None
    release_status: str
    status: str
    evidence_ref: str | None
    decision_reason: str
    submitted_at: datetime | None
    approved_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class EscrowAccountResponse(BaseModel):
    id: int
    order_id: int
    artisan_id: int | None
    buyer_profile_id: int | None
    total_order_amount_paise: int
    commission_rate_bps: int
    platform_commission_paise: int
    artisan_entitlement_paise: int
    total_funded_paise: int
    total_held_paise: int
    remaining_balance_paise: int
    released_paise: int
    total_released_artisan_paise: int
    total_commission_released_paise: int
    total_refunded_paise: int
    currency: str
    status: str
    is_simulated: bool
    created_at: datetime
    funded_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime
    milestones: list[EscrowMilestoneResponse] = Field(default_factory=list)


class EscrowSummaryResponse(BaseModel):
    escrow: EscrowAccountResponse
    released_milestones: int
    total_milestones: int
    next_milestone_id: int | None
    next_milestone_name: str | None
    next_milestone_amount_paise: int | None
    event_count: int
    open_dispute_count: int
    is_simulated: bool = True


class TransactionEventResponse(BaseModel):
    id: int
    escrow_account_id: int
    order_id: int | None
    event_sequence: int
    event_type: str
    actor_user_id: int | None
    actor_role: str
    amount_paise: int
    currency: str
    previous_balance_paise: int
    new_balance_paise: int
    related_approval_id: int | None
    related_milestone_id: int | None
    idempotency_key: str | None
    is_simulated: bool
    payload_summary: str
    previous_event_hash: str
    current_event_hash: str
    created_at: datetime


class ReconciliationResponse(BaseModel):
    escrow_id: int
    order_id: int
    status: str
    total_funded_paise: int
    remaining_balance_paise: int
    total_released_artisan_paise: int
    total_commission_released_paise: int
    total_refunded_paise: int
    accounted_total_paise: int
    milestone_allocation_sum_paise: int
    artisan_entitlement_paise: int
    is_balanced: bool
    discrepancies: list[str]
    is_simulated: bool


class LedgerIntegrityResponse(BaseModel):
    escrow_id: int
    is_valid: bool
    event_count: int
    mismatches: list[dict[str, Any]]
    tamper_evident_note: str


class DispatchOrderRequest(BaseModel):
    shipping_reference: str = Field(min_length=2, max_length=120)
    courier_name: str = Field(min_length=2, max_length=120)
    expected_delivery_date: str = Field(default="", max_length=64)
    final_product_evidence_note: str = Field(default="", max_length=1000)
    fingerprint_id: int | None = None


class AcceptDeliveryRequest(BaseModel):
    manual_review_approved: bool = False
    manual_review_note: str = Field(default="", max_length=1000)


class OrderDeliveryResponse(BaseModel):
    id: int
    order_id: int
    registered_fingerprint_id: int | None
    fingerprint_locked: bool
    dispatched_by_user_id: int | None
    dispatch_date: datetime | None
    shipping_reference: str
    courier_name: str
    expected_delivery_date: str
    final_product_evidence_note: str
    receipt_confirmed: bool
    receipt_confirmed_by_user_id: int | None
    receipt_confirmed_at: datetime | None
    latest_verification_id: int | None
    verification_status: str
    manual_review_outcome: str | None
    manual_review_note: str
    delivery_accepted: bool
    delivery_accepted_by_user_id: int | None
    delivery_accepted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DeliveryVerificationResponse(BaseModel):
    delivery: OrderDeliveryResponse
    verification_id: int
    outcome: str
    quality_status: str
    exact_duplicate: bool
    similarity_score: float | None
    decision_explanation: str
    recommended_next_action: str
    sift_match_count: int | None
    orb_match_count: int | None
    ransac_inlier_count: int | None
    dinov2_similarity: float | None
    escrow_status: str | None


class DisputeCreateRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=2000)


class DisputeResolveRequest(BaseModel):
    outcome: str = Field(pattern="^(RESUME_WORKFLOW|REFUND_UNRELEASED|PARTIAL_ALLOCATION)$")
    notes: str = Field(default="", max_length=2000)
    refund_to_buyer_paise: int = Field(default=0, ge=0)
    release_to_artisan_paise: int = Field(default=0, ge=0)
    commission_paise: int = Field(default=0, ge=0)


class DisputeEvidenceResponse(BaseModel):
    id: int
    dispute_id: int
    submitted_by_user_id: int
    description: str
    file_path: str | None
    file_hash: str | None
    created_at: datetime


class DisputeResponse(BaseModel):
    id: int
    order_id: int
    escrow_account_id: int
    raised_by_user_id: int
    reason: str
    description: str
    status: str
    assigned_reviewer_id: int | None
    resolution_outcome: str
    resolution_notes: str
    approval_request_id: int | None
    created_at: datetime
    resolved_at: datetime | None
    evidences: list[DisputeEvidenceResponse] = Field(default_factory=list)


class ArtisanEarningsResponse(BaseModel):
    artisan_id: int
    total_orders_with_escrow: int
    total_gross_order_value_paise: int
    total_commission_paise: int
    total_entitlement_paise: int
    total_released_paise: int
    total_pending_held_paise: int
    total_refunded_paise: int
    escrows: list[EscrowAccountResponse]
    is_simulated: bool = True


class BuyerTransactionsResponse(BaseModel):
    buyer_profile_id: int | None
    total_escrows: int
    total_funded_paise: int
    total_held_paise: int
    total_released_artisan_paise: int
    total_commission_released_paise: int
    total_refunded_paise: int
    escrows: list[EscrowAccountResponse]
    recent_events: list[TransactionEventResponse]
    is_simulated: bool = True


class VoiceFinancialQueryRequest(BaseModel):
    order_id: int | None = None
    escrow_id: int | None = None
    question: str = Field(min_length=2, max_length=1000)
    language: str = Field(default="auto", max_length=32)


class VoiceFinancialQueryResponse(BaseModel):
    order_id: int | None
    escrow_id: int | None
    financial_summary: dict[str, Any]
    answer: str
    ai_used: bool
    disclaimer: str
