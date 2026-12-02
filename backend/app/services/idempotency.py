"""Idempotency-Key enforcement for payment & escrow state-changing endpoints."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, Unprocessable
from app.models.audit import IdempotencyKey

_KEY_RE = re.compile(r"^[A-Za-z0-9_\-:.]{8,128}$")


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def validate_key(raw_key: str | None) -> str:
    if not raw_key:
        raise AppError("Idempotency-Key header is required", code="idempotency_key_required", status_code=400)
    if not _KEY_RE.match(raw_key):
        raise Unprocessable("Idempotency-Key must be 8-128 URL-safe characters")
    return raw_key


def fingerprint_request(endpoint: str, payload: Any) -> str:
    canonical = json.dumps({"endpoint": endpoint, "payload": payload}, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def check_replay(db: Session, *, user_id: uuid.UUID, key: str, endpoint: str, req_hash: str) -> JSONResponse | None:
    existing = db.scalar(
        select(IdempotencyKey).where(IdempotencyKey.user_id == user_id, IdempotencyKey.key == key)
    )
    if not existing:
        return None
    if _as_utc(existing.expires_at) <= datetime.now(UTC):
        db.delete(existing)
        db.flush()
        return None
    if existing.endpoint != endpoint or existing.request_hash != req_hash:
        raise Unprocessable(
            "Idempotency-Key was already used with a different request", code="idempotency_key_payload_mismatch"
        )
    return JSONResponse(
        existing.response_body, status_code=existing.response_status, headers={"Idempotency-Replayed": "true"}
    )


def save_response(
    db: Session,
    *,
    user_id: uuid.UUID,
    key: str,
    endpoint: str,
    req_hash: str,
    status_code: int,
    body: dict[str, Any],
) -> None:
    ttl = get_settings().idempotency_ttl_hours
    db.add(
        IdempotencyKey(
            user_id=user_id,
            key=key,
            endpoint=endpoint,
            request_hash=req_hash,
            response_status=status_code,
            response_body=body,
            expires_at=datetime.now(UTC) + timedelta(hours=ttl),
        )
    )
