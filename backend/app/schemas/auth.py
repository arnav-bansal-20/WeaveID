"""Authentication and user registration schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    role: Literal["artisan", "buyer", "admin"] = "artisan"
    state: str = Field(default="", max_length=100)
    village_or_town: str = Field(default="", max_length=150)
    preferred_language: str = Field(default="hi", max_length=64)
    city: str = Field(default="", max_length=100)
    buyer_type: str = Field(default="individual", max_length=64)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserSummary(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary
