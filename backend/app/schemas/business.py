"""Schemas for Matching, Pricing, Negotiations, Approvals, Simulated Outreach, and Orders."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


# --- Pricing ---
class PricingCalculateRequest(BaseModel):
    product_id: int | None = None
    unit_price_paise: int | None = Field(default=None, gt=0)
    quantity: int = Field(ge=1)
    production_cost_paise: int | None = Field(default=None, ge=0)
    asking_price_paise: int | None = Field(default=None, gt=0)
    minimum_acceptable_price_paise: int | None = Field(default=None, gt=0)
    max_discount_pct: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("90"))
    commission_rate_bps: int = Field(default=500, ge=0, le=9999)


class PricingPublicResponse(BaseModel):
    unit_price_paise: int
    quantity: int
    gross_sales_paise: int
    commission_rate_bps: int
    platform_commission_paise: int
    estimated_artisan_net_receipt_paise: int
    commission_note: str


class PricingOwnerResponse(PricingPublicResponse):
    total_production_cost_paise: int
    estimated_artisan_profit_paise: int
    discount_amount_paise: int
    minimum_permitted_unit_price_paise: int
    is_within_permitted_range: bool


class OfferValidateRequest(BaseModel):
    product_id: int
    offered_unit_price_paise: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1)


class OfferValidateBuyerResponse(BaseModel):
    product_id: int
    offered_unit_price_paise: int
    quantity: int
    is_acceptable: bool
    reason: str


class OfferValidateOwnerResponse(OfferValidateBuyerResponse):
    minimum_permitted_unit_price_paise: int


# --- Buyer Matching ---
class ScoreBreakdown(BaseModel):
    product_and_style: int
    fabric: int
    price: int
    quantity: int
    manufacturing: int


class MatchResponse(BaseModel):
    match_id: int
    product_id: int
    buyer_profile_id: int
    buyer_code: str | None
    buyer_name: str
    location: str
    buyer_type: str
    requested_product: str
    budget_min_paise: int
    budget_max_paise: int
    required_quantity_min: int
    required_quantity_max: int
    proposed_quantity: int
    proposed_unit_price_paise: int | None
    estimated_order_value_paise: int | None
    compatibility_score: int
    score_breakdown: ScoreBreakdown
    eligibility_status: str
    explanation: str
    conditional_requirements: str
    is_stale: bool
    is_simulated: bool
    created_at: datetime


# --- Negotiations ---
class NegotiationCreateRequest(BaseModel):
    product_id: int
    buyer_profile_id: int | None = None
    match_id: int | None = None
    requested_quantity: int = Field(ge=1)
    initial_offer_paise: int | None = Field(default=None, gt=0)
    expires_hours: int = Field(default=48, ge=1, le=720)


class NegotiationOfferRequest(BaseModel):
    offered_quantity: int = Field(ge=1)
    unit_price_paise: int = Field(gt=0)
    note: str = Field(default="", max_length=1000)


class NegotiationActionNote(BaseModel):
    note: str = Field(default="", max_length=1000)


class NegotiationOfferResponse(BaseModel):
    offer_id: int
    negotiation_id: int
    product_id: int
    offered_quantity: int
    unit_price_paise: int
    total_amount_paise: int
    offering_party: str
    offer_status: str
    note: str
    created_at: datetime


class NegotiationResponse(BaseModel):
    id: int
    product_id: int
    buyer_profile_id: int
    match_id: int | None
    requested_quantity: int
    initial_asking_price_paise: int
    offered_unit_price_paise: int
    counter_unit_price_paise: int | None
    current_unit_price_paise: int
    agreed_unit_price_paise: int | None
    agreed_quantity: int | None
    status: str
    is_simulated: bool
    expires_at: datetime | None
    created_at: datetime
    offers: list[NegotiationOfferResponse] = []


# --- Approvals ---
class ApprovalDecisionInput(BaseModel):
    reason: str = Field(default="", max_length=1000)
    idempotency_key: str | None = Field(default=None, max_length=80)


class ApprovalCardResponse(BaseModel):
    approval_id: int
    approval_type: str
    requesting_user_id: int | None
    approving_user_id: int
    product_id: int | None
    buyer_profile_id: int | None
    negotiation_id: int | None
    offer_id: int | None
    proposed_quantity: int
    proposed_unit_price_paise: int
    proposed_total_value_paise: int
    conditions: str
    summary: str
    status: str
    record_version_hash: str
    decision_reason: str
    execution_result: str
    created_at: datetime
    expires_at: datetime | None
    decided_at: datetime | None
    executed_at: datetime | None


# --- Simulated Outreach ---
class OutreachDraftCreateRequest(BaseModel):
    product_id: int
    buyer_profile_id: int
    match_id: int | None = None
    proposed_quantity: int = Field(ge=1)
    proposed_unit_price_paise: int = Field(gt=0)


class SimulatedOutreachResponse(BaseModel):
    id: int
    artisan_id: int
    product_id: int
    buyer_profile_id: int
    match_id: int | None
    approval_request_id: int | None
    proposed_quantity: int
    proposed_unit_price_paise: int
    draft_message: str
    status: str
    is_simulated: bool
    created_at: datetime
    approved_at: datetime | None
    sent_at: datetime | None


# --- Orders ---
class OrderCreateRequest(BaseModel):
    product_id: int
    buyer_profile_id: int | None = None
    negotiation_id: int | None = None
    offer_id: int | None = None
    quantity: int = Field(ge=1)
    unit_price_paise: int = Field(gt=0)
    simulated_buyer_accepted: bool = False


class OrderAcceptSimulatedRequest(BaseModel):
    note: str = Field(default="Simulated buyer acceptance recorded", max_length=500)


class OrderCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by participant", max_length=500)


class OrderEventResponse(BaseModel):
    id: int
    from_status: str
    to_status: str
    note: str
    is_simulated: bool
    created_at: datetime


class OrderResponse(BaseModel):
    id: int
    order_code: str
    artisan_id: int
    buyer_profile_id: int
    product_id: int
    order_item_id: int
    quantity: int
    agreed_unit_price_paise: int
    total_value_paise: int
    commission_rate_bps: int
    commission_amount_paise: int
    estimated_net_receipt_paise: int
    approval_id: int | None
    negotiation_id: int | None
    offer_id: int | None
    buyer_accepted: bool
    buyer_acceptance_type: str
    status: str
    is_simulated: bool
    created_at: datetime
    updated_at: datetime
    product_name: str | None = None
    product_image_url: str | None = None
    escrow_id: int | None = None
    escrow_status: str | None = None
    delivery_status: str | None = None
    verification_status: str | None = None
    registered_fingerprint_id: int | None = None
