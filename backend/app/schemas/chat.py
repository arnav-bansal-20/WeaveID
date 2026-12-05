"""Core AI chat schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=120)
    language: str = Field(default="auto", max_length=32)
    current_page: str | None = Field(default=None, max_length=120)
    catalogue_id: str | None = Field(default=None, max_length=32)
    product_id: int | None = None
    negotiation_id: int | None = None
    order_id: int | None = None
    escrow_id: int | None = None
    fingerprint_id: int | None = None
    verification_id: int | None = None


class VoiceProposalRequest(BaseModel):
    """Converts a voice-originated proposal into a pending authenticated ApprovalRequest (never auto-executes)."""

    proposed_action: str = Field(min_length=2, max_length=64)
    product_id: int | None = None
    buyer_profile_id: int | None = None
    negotiation_id: int | None = None
    offer_id: int | None = None
    quantity: int = Field(default=1, ge=1)
    unit_price_paise: int = Field(default=0, ge=0)
    spoken_transcript: str = Field(default="", max_length=2000)


class ChatResponse(BaseModel):
    session_id: str
    agent_id: str
    reply: str
    http_status: int
    latency_ms: int
    context_label: str = ""
    context_fields: list[str] = Field(default_factory=list)
    tools_called: list[str] = Field(default_factory=list)
    correlation_id: str = ""


class ChatToolActionRequest(BaseModel):
    action: str = Field(min_length=2, max_length=64)
    question: str = Field(default="", max_length=2000)
    language: str = Field(default="auto", max_length=32)
    current_page: str | None = Field(default=None, max_length=120)
    catalogue_id: str | None = Field(default=None, max_length=32)
    product_id: int | None = None
    negotiation_id: int | None = None
    order_id: int | None = None
    escrow_id: int | None = None
    fingerprint_id: int | None = None
    verification_id: int | None = None


class ChatToolActionResponse(BaseModel):
    action: str
    answer: str
    tools_called: list[str]
    context_fields: list[str]
    data: dict[str, object] = Field(default_factory=dict)
    ai_used: bool = False
    correlation_id: str = ""
    disclaimer: str = ""


class SessionSummaryResponse(BaseModel):
    session_key: str
    channel: str
    agent_id: str
    language: str
    status: str
    created_at: datetime


class MessageItemResponse(BaseModel):
    id: int
    role: str
    content: str
    http_status: int | None
    latency_ms: int | None
    created_at: datetime
