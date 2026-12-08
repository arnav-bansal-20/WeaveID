"""Voice Agent session routes keeping Lyzr API credentials strictly server-side."""

from __future__ import annotations

import secrets
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models.ai_approval import ConversationSession
from app.models.user import User
from app.schemas.voice import VoiceEndRequest, VoiceEndResponse, VoiceStartRequest, VoiceStartResponse
from app.security.deps import get_current_user
from app.services.ai_context_service import build_structured_backend_context, record_diagnostic_event
from app.services.lyzr_client import LyzrClient
from app.utils.rate_limiter import SlidingWindowRateLimiter

router = APIRouter(prefix="/api/voice", tags=["ai-voice"])

_voice_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)


def get_voice_lyzr_client(settings: Settings = Depends(get_settings)) -> LyzrClient:
    return LyzrClient(settings)


@router.post("/start", response_model=VoiceStartResponse)
async def start_voice_session(
    payload: VoiceStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    lyzr: LyzrClient = Depends(get_voice_lyzr_client),
) -> VoiceStartResponse:
    if not _voice_limiter.allow(f"voice:{current_user.id}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many voice session starts; please wait a moment",
        )

    # Mark any expired active voice sessions for this user as ended to keep DB tidy
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.voice_max_session_seconds)
    stale_rows = (
        db.query(ConversationSession)
        .filter(
            ConversationSession.user_id == current_user.id,
            ConversationSession.channel == "voice",
            ConversationSession.status == "active",
            ConversationSession.created_at < cutoff,
        )
        .all()
    )
    for row in stale_rows:
        row.status = "ended"
        row.ended_at = datetime.now(timezone.utc)

    assembled = build_structured_backend_context(
        db,
        current_user,
        current_page=payload.current_page,
        catalogue_id=payload.catalogue_id,
        product_id=payload.product_id,
        negotiation_id=payload.negotiation_id,
        order_id=payload.order_id,
        escrow_id=payload.escrow_id,
        fingerprint_id=payload.fingerprint_id,
        verification_id=payload.verification_id,
        execute_tools=False,
    )

    room_name = f"weaveid-{settings.resolved_instance_id}-u{current_user.id}-{int(time.time())}-{secrets.token_hex(3)}"
    user_identity = f"weaveid_voice_{settings.resolved_instance_id}_u{current_user.id}"

    result = await lyzr.start_voice_session(user_identity=user_identity, room_name=room_name)
    actual_room = str(result["room_name"])

    session = ConversationSession(
        session_key=f"voice_{actual_room}",
        user_id=current_user.id,
        channel="voice",
        agent_id=settings.lyzr_voice_agent_id,
        language=payload.language.strip() or "auto",
        room_name=actual_room,
        status="active",
        max_duration_seconds=settings.voice_max_session_seconds,
    )
    db.add(session)
    db.commit()

    diag = record_diagnostic_event(
        user_id=current_user.id,
        user_role=current_user.role.name,
        agent_id=settings.lyzr_voice_agent_id,
        channel="voice_start",
        session_id=session.session_key,
        current_page=payload.current_page,
        product_id=payload.product_id,
        catalogue_id=payload.catalogue_id,
        order_id=payload.order_id,
        escrow_id=payload.escrow_id,
        fingerprint_id=payload.fingerprint_id,
        verification_id=payload.verification_id,
        context_fields=assembled.context_fields,
        tools_called=assembled.tools_called,
        lyzr_http_status=200 if result.get("token") else 500,
        latency_ms=None,
        source_mode="live_lyzr_voice",
    )

    return VoiceStartResponse(
        session_key=session.session_key,
        room_name=actual_room,
        livekit_url=str(result["livekit_url"]),
        token=str(result["token"]),
        agent_dispatched=bool(result["agent_dispatched"]),
        max_duration_seconds=settings.voice_max_session_seconds,
        context_label=assembled.context_label,
        context_fields=assembled.context_fields,
        voice_context_prompt=assembled.voice_summary,
        context_sync_supported=True,
        correlation_id=str(diag["correlation_id"]),
    )


@router.post("/end", response_model=VoiceEndResponse)
async def end_voice_session(
    payload: VoiceEndRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    lyzr: LyzrClient = Depends(get_voice_lyzr_client),
) -> VoiceEndResponse:
    room = payload.room_name.strip()
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.room_name == room, ConversationSession.channel == "voice")
        .first()
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Voice session not found")
    if session.user_id != current_user.id and current_user.role.name != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to end this voice session")

    lyzr_status = await lyzr.end_voice_session(room_name=room)
    session.status = "ended"
    session.ended_at = datetime.now(timezone.utc)
    db.commit()

    return VoiceEndResponse(room_name=room, status="ended", lyzr_status_code=lyzr_status)
