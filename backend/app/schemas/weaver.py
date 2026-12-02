from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMResponse, StrictRequest


class WeaverProfileUpdate(StrictRequest):
    region: str = Field(default="", max_length=120)
    craft: str = Field(default="", max_length=120)
    bio: str = Field(default="", max_length=2000)
    loom_type: str = Field(default="", max_length=80)


class WeaverProfileOut(ORMResponse):
    user_id: uuid.UUID
    region: str
    craft: str
    bio: str
    loom_type: str
    verified: bool
    updated_at: datetime
