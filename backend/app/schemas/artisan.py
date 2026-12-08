"""Artisan profile schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ArtisanProfileResponse(BaseModel):
    id: int
    user_id: int
    display_name: str
    village_or_town: str
    state: str
    preferred_language: str
    textile_specialization: str
    production_capacity_monthly: int | None
    contact_phone: str
    contact_notes: str
    profile_status: str


class ArtisanProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=150)
    village_or_town: str | None = Field(default=None, max_length=150)
    state: str | None = Field(default=None, max_length=100)
    preferred_language: str | None = Field(default=None, max_length=64)
    textile_specialization: str | None = Field(default=None, max_length=255)
    production_capacity_monthly: int | None = Field(default=None, ge=0, le=100000)
    contact_phone: str | None = Field(default=None, max_length=32)
    contact_notes: str | None = Field(default=None, max_length=1000)
