from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field, field_validator

from app.schemas.common import ORMResponse, StrictRequest


class RegisterRequest(StrictRequest):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    # Admins are provisioned out-of-band (seed/CLI), never via public registration.
    role: Literal["weaver", "buyer"]
    display_name: str = Field(min_length=2, max_length=120)

    @field_validator("password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        has_alpha = any(c.isalpha() for c in v)
        has_digit = any(c.isdigit() for c in v)
        if not (has_alpha and has_digit):
            raise ValueError("password must contain at least one letter and one digit")
        return v


class LoginRequest(StrictRequest):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(StrictRequest):
    refresh_token: str = Field(min_length=20, max_length=256)


class LogoutRequest(StrictRequest):
    refresh_token: str = Field(min_length=20, max_length=256)


class TokenResponse(ORMResponse):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    refresh_token: str


class UserOut(ORMResponse):
    id: uuid.UUID
    email: str
    role: str
    display_name: str
    is_active: bool
    created_at: datetime
