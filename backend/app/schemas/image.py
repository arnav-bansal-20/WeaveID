from __future__ import annotations

import uuid
from datetime import datetime

from app.schemas.common import ORMResponse


class ImageOut(ORMResponse):
    id: uuid.UUID
    owner_id: uuid.UUID
    purpose: str
    mime: str
    width: int
    height: int
    size_bytes: int
    sha256: str
    created_at: datetime


class PresignedUrlOut(ORMResponse):
    image_id: uuid.UUID
    url: str
    expires_in: int
