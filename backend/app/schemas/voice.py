"""Voice agent session schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class VoiceStartRequest(BaseModel):
    language: str = Field(default="auto", max_length=32)
    current_page: str | None = Field(default=None, max_length=120)
    catalogue_id: str | None = Field(default=None, max_length=32)
    product_id: int | None = None
    negotiation_id: int | None = None
    order_id: int | None = None
    escrow_id: int | None = None
    fingerprint_id: int | None = None
    verification_id: int | None = None


class VoiceStartResponse(BaseModel):
    session_key: str
    room_name: str
    livekit_url: str
    token: str
    agent_dispatched: bool
    max_duration_seconds: int
    context_label: str = ""
    context_fields: list[str] = Field(default_factory=list)
    voice_context_prompt: str = ""
    context_sync_supported: bool = False
    correlation_id: str = ""


class VoiceEndRequest(BaseModel):
    room_name: str = Field(min_length=3, max_length=120)


class VoiceEndResponse(BaseModel):
    room_name: str
    status: str
    lyzr_status_code: int
