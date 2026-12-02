from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class StrictRequest(BaseModel):
    """Rejects unknown fields so callers cannot smuggle internal columns (mass assignment)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
