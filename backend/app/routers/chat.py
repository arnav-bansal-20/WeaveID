"""Core Agent chat routes with user-isolated persistent history and sanitized backend context."""

from __future__ import annotations

import io
import json
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database import get_db
from app.models.ai_approval import ApprovalRequest, ConversationMessage, ConversationSession
from app.models.escrow import Dispute, EscrowAccount, OrderDelivery
from app.models.marketplace import BuyerMatch, CatalogueItem, Negotiation, Order, Product
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.schemas.business import ApprovalCardResponse
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ChatToolActionRequest,
    ChatToolActionResponse,
    MessageItemResponse,
    SessionSummaryResponse,
    VoiceProposalRequest,
)
from app.schemas.escrow import VoiceFinancialQueryRequest, VoiceFinancialQueryResponse
from app.security.deps import get_current_user
from app.services.ai_context_service import (
    authorize_chat_negotiation as _authorize_chat_negotiation,
    authorize_chat_order as _authorize_chat_order,
    build_structured_backend_context,
    compute_seller_earnings_summary,
    escrow_financial_snapshot as _escrow_financial_snapshot,
    get_recent_diagnostics,
    record_diagnostic_event,
)
from app.services.approval_engine import create_approval_request
from app.services.lyzr_client import LyzrClient
from app.utils.rate_limiter import SlidingWindowRateLimiter

router = APIRouter(prefix="/api/chat", tags=["ai-chat"])

_chat_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)


def get_lyzr_client(settings: Settings = Depends(get_settings)) -> LyzrClient:
    return LyzrClient(settings)


def _build_sanitized_backend_context(db: Session, user: User, payload: ChatRequest) -> str:
    """Backward-compatible helper delegating to role-aware context assembly."""
    return build_structured_backend_context(
        db,
        user,
        current_page=payload.current_page,
        catalogue_id=payload.catalogue_id,
        product_id=payload.product_id,
        negotiation_id=payload.negotiation_id,
        order_id=payload.order_id,
        escrow_id=payload.escrow_id,
        fingerprint_id=payload.fingerprint_id,
        verification_id=payload.verification_id,
        message=payload.message,
        execute_tools=False,
    ).prompt_block


@router.post("", response_model=ChatResponse)
async def chat_with_core_agent(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    lyzr: LyzrClient = Depends(get_lyzr_client),
) -> ChatResponse:
    if not _chat_limiter.allow(f"chat:{current_user.id}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many AI chat requests; please wait a moment",
        )

    if payload.session_id:
        session = (
            db.query(ConversationSession)
            .filter(ConversationSession.session_key == payload.session_id.strip())
            .first()
        )
        if session is not None and session.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Session belongs to another user")
        if session is None:
            session = ConversationSession(
                session_key=payload.session_id.strip(),
                user_id=current_user.id,
                channel="chat",
                agent_id=settings.lyzr_core_agent_id,
                language=payload.language.strip() or "auto",
                status="active",
            )
            db.add(session)
            db.flush()
    else:
        session_key = f"weaveid_chat_{settings.resolved_instance_id}_{current_user.id}_{uuid.uuid4().hex[:12]}"
        session = ConversationSession(
            session_key=session_key,
            user_id=current_user.id,
            channel="chat",
            agent_id=settings.lyzr_core_agent_id,
            language=payload.language.strip() or "auto",
            status="active",
        )
        db.add(session)
        db.flush()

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
        message=payload.message,
        execute_tools=True,
    )
    lang_hint = f"\nRequested language: {payload.language.strip()}" if payload.language and payload.language.strip() != "auto" else ""
    outbound_message = f"{assembled.prompt_block}{lang_hint}\n\nUser message: {payload.message}"

    db.add(ConversationMessage(session_id=session.id, role="user", content=payload.message))
    db.commit()

    derived_user_identity = f"weaveid_{settings.resolved_instance_id}_u{current_user.id}"
    result = await lyzr.send_chat(
        user_identity=derived_user_identity,
        session_id=session.session_key,
        message=outbound_message,
    )

    db.add(
        ConversationMessage(
            session_id=session.id,
            role="assistant",
            content=str(result["reply"]),
            http_status=int(result["http_status"]),
            latency_ms=int(result["latency_ms"]),
        )
    )
    db.commit()

    diag = record_diagnostic_event(
        user_id=current_user.id,
        user_role=current_user.role.name,
        agent_id=settings.lyzr_core_agent_id,
        channel="core_chat",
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
        lyzr_http_status=int(result["http_status"]),
        latency_ms=int(result["latency_ms"]),
        source_mode="backend_tool_with_core" if assembled.tools_called else "live_lyzr_core",
    )

    return ChatResponse(
        session_id=session.session_key,
        agent_id=settings.lyzr_core_agent_id,
        reply=str(result["reply"]),
        http_status=int(result["http_status"]),
        latency_ms=int(result["latency_ms"]),
        context_label=assembled.context_label,
        context_fields=assembled.context_fields,
        tools_called=assembled.tools_called,
        correlation_id=str(diag["correlation_id"]),
    )


@router.post("/tool-action", response_model=ChatToolActionResponse)
async def execute_ai_tool_action(
    payload: ChatToolActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    lyzr: LyzrClient = Depends(get_lyzr_client),
) -> ChatToolActionResponse:
    """Execute an authorized backend marketplace/verification lookup or tool and explain via Core Agent."""
    if not _chat_limiter.allow(f"chat_tool:{current_user.id}"):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many tool requests; wait a moment")

    action = payload.action.strip().lower()
    allowed_actions = {
        "find_buyers",
        "suggest_price",
        "seller_earnings",
        "escrow_status",
        "inventory_check",
        "verification_explain",
        "catalogue_similar",
    }
    if action not in allowed_actions:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Unsupported AI tool action '{action}'")

    if action in {"find_buyers", "suggest_price", "seller_earnings", "inventory_check"} and current_user.role.name not in {"artisan", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Seller action restricted to artisans/admins")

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
        message=payload.question or action.replace("_", " "),
        execute_tools=True,
        explicit_tool_action=action,
    )

    deterministic = "Verified database context retrieved."
    if action == "seller_earnings":
        se = assembled.tool_result_data.get("seller_earnings") or compute_seller_earnings_summary(db, current_user)
        assembled.tools_called.append("query_seller_earnings")
        deterministic = (
            f"Simulated Earnings Summary: Released to artisan: INR {se.get('total_released_artisan_inr', 0):.2f}; "
            f"Held in escrow: INR {se.get('total_held_in_escrow_inr', 0):.2f}; "
            f"Total entitlement across {se.get('escrow_count', 0)} escrow(s): INR {se.get('total_entitlement_inr', 0):.2f}."
        )
    elif action == "find_buyers":
        matches = assembled.tool_result_data.get("buyer_matches") or []
        elig = assembled.tool_result_data.get("eligible_count", 0)
        if matches:
            top = matches[0]
            deterministic = (
                f"Live matching found {elig} eligible simulated buyer(s). "
                f"Top match: {top.get('buyer_name')} ({top.get('city')}) — score {top.get('score')}/100, "
                f"qty {top.get('proposed_qty')}, suggested INR {top.get('proposed_unit_price_inr')}."
            )
        else:
            deterministic = "Matching ran against the simulated buyer directory, with 0 matching buyer requirements currently active for this product."
    elif action == "suggest_price":
        pg = assembled.tool_result_data.get("price_guidance") or {}
        if pg:
            deterministic = (
                f"Margin-protected asking price band: INR {pg.get('suggested_min_inr')} to INR {pg.get('suggested_max_inr')} "
                f"(recommended INR {pg.get('recommended_asking_inr')}; current INR {pg.get('current_asking_inr')}). "
                f"Basis: {pg.get('basis')}."
            )
    elif action == "inventory_check" and "product" in assembled.ctx:
        p = assembled.ctx["product"]
        deterministic = (
            f"Inventory for {p['name']}: {p['available_stock']} available, "
            f"{p.get('reserved_stock', 0)} reserved, {p.get('sold_stock', 0)} sold."
        )
    elif action == "verification_explain" and "verification_result" in assembled.ctx:
        v = assembled.ctx["verification_result"]
        deterministic = (
            f"Verification #{v['verification_id']}: {v['outcome']} (quality: {v['quality_status']}). "
            f"{v['decision_explanation']} Next: {v['recommended_next_action']}"
        )
    elif action == "catalogue_similar" and "catalogue_item" in assembled.ctx:
        c = assembled.ctx["catalogue_item"]
        cnt = len(c.get("matching_artisan_listings", []))
        deterministic = (
            f"{c['id']} ({c['name']}, {c['region']}): reference INR {c.get('reference_price_inr')}. "
            f"Found {cnt} related live artisan listing(s)."
        )

    ai_used = False
    answer = deterministic
    lyzr_status: int | None = None
    latency_ms: int | None = None
    if settings.lyzr_api_key:
        prompt = (
            f"{assembled.prompt_block}\n"
            f"Tool action executed: {action}\n"
            f"Deterministic SQLite result: {deterministic}\n"
            f"Requested language: {payload.language}\n"
            f"User question: {payload.question or deterministic}"
        )
        try:
            res = await lyzr.send_chat(
                user_identity=f"weaveid_tool_{settings.resolved_instance_id}_u{current_user.id}",
                session_id=f"weaveid_tool_{settings.resolved_instance_id}_{current_user.id}_{uuid.uuid4().hex[:8]}",
                message=prompt,
            )
            lyzr_status = int(res.get("http_status") or 200)
            latency_ms = int(res.get("latency_ms") or 0)
            if str(res.get("reply") or "").strip():
                answer = str(res["reply"]).strip()
                ai_used = True
        except Exception:
            ai_used = False

    diag = record_diagnostic_event(
        user_id=current_user.id,
        user_role=current_user.role.name,
        agent_id=settings.lyzr_core_agent_id,
        channel="tool_action",
        session_id=None,
        current_page=payload.current_page,
        product_id=payload.product_id,
        catalogue_id=payload.catalogue_id,
        order_id=payload.order_id,
        escrow_id=payload.escrow_id,
        fingerprint_id=payload.fingerprint_id,
        verification_id=payload.verification_id,
        context_fields=assembled.context_fields,
        tools_called=assembled.tools_called,
        lyzr_http_status=lyzr_status,
        latency_ms=latency_ms,
        source_mode="backend_tool_with_core" if ai_used else "backend_fallback",
    )

    return ChatToolActionResponse(
        action=action,
        answer=answer,
        tools_called=list(dict.fromkeys(assembled.tools_called)),
        context_fields=assembled.context_fields,
        data=assembled.tool_result_data or assembled.ctx,
        ai_used=ai_used,
        correlation_id=str(diag["correlation_id"]),
        disclaimer="All figures come from the WeaveID SQLite database. Simulated marketplace/escrow values cannot move real money or bypass user approval.",
    )


@router.get("/diagnostics")
def list_ai_integration_diagnostics(
    limit: int = 20,
    current_user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    """Return recent non-secret AI context & tool call traces for debugging."""
    return get_recent_diagnostics(current_user, limit=limit)


@router.post("/voice-proposal", response_model=ApprovalCardResponse, status_code=status.HTTP_201_CREATED)
def stage_voice_proposal_for_approval(
    payload: VoiceProposalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApprovalCardResponse:
    """Convert a spoken/voice AI proposal into a PENDING_APPROVAL card requiring explicit user confirmation."""
    allowed_voice_actions = {
        "publish_listing",
        "price_change",
        "buyer_outreach",
        "negotiated_offer_acceptance",
        "order_confirmation",
    }
    action_clean = payload.proposed_action.strip()
    if action_clean not in allowed_voice_actions:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported voice proposal action '{action_clean}'; payment actions must use verified escrow routes",
        )

    approving_user_id = current_user.id
    if payload.product_id is not None:
        prod = db.query(Product).options(joinedload(Product.artisan)).filter(Product.id == payload.product_id).first()
        if prod is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        if current_user.role.name != "admin" and prod.artisan.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this product")
        approving_user_id = prod.artisan.user_id

    req = create_approval_request(
        db,
        requesting_user_id=current_user.id,
        approving_user_id=approving_user_id,
        proposed_action=payload.proposed_action.strip(),
        product_id=payload.product_id,
        buyer_profile_id=payload.buyer_profile_id,
        negotiation_id=payload.negotiation_id,
        offer_id=payload.offer_id,
        quantity=payload.quantity,
        unit_price_paise=payload.unit_price_paise,
        total_value_paise=payload.quantity * payload.unit_price_paise,
        conditions=f"voice_originated=true;transcript={payload.spoken_transcript[:200]}",
        summary=f"Voice proposal awaiting explicit approval: {payload.proposed_action}",
        expires_hours=settings.approval_expiry_hours,
    )
    db.commit()
    db.refresh(req)
    return ApprovalCardResponse(
        approval_id=req.id,
        approval_type=req.proposed_action,
        requesting_user_id=req.requesting_user_id,
        approving_user_id=req.approving_user_id,
        product_id=req.product_id,
        buyer_profile_id=req.buyer_profile_id,
        negotiation_id=req.negotiation_id,
        offer_id=req.offer_id,
        proposed_quantity=req.quantity,
        proposed_unit_price_paise=req.unit_price_paise,
        proposed_total_value_paise=req.total_value_paise,
        conditions=req.conditions,
        summary=req.summary,
        status=req.status,
        record_version_hash=req.record_version_hash,
        decision_reason=req.decision_reason,
        execution_result=req.execution_result,
        created_at=req.created_at,
        expires_at=req.expires_at,
        decided_at=req.decided_at,
        executed_at=req.executed_at,
    )


@router.get("/sessions", response_model=list[SessionSummaryResponse])
def list_my_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionSummaryResponse]:
    rows = (
        db.query(ConversationSession)
        .filter(
            ConversationSession.user_id == current_user.id,
            ConversationSession.channel == "chat",
        )
        .order_by(ConversationSession.id.desc())
        .all()
    )
    return [
        SessionSummaryResponse(
            session_key=r.session_key,
            channel=r.channel,
            agent_id=r.agent_id,
            language=r.language,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/sessions/{session_id}/messages", response_model=list[MessageItemResponse])
def get_chat_session_messages(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MessageItemResponse]:
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.session_key == session_id.strip())
        .first()
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found")
    if session.user_id != current_user.id and current_user.role.name != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this session")

    msgs = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.session_id == session.id)
        .order_by(ConversationMessage.id.asc())
        .all()
    )
    return [
        MessageItemResponse(
            id=m.id,
            role=m.role,
            content=m.content,
            http_status=m.http_status,
            latency_ms=m.latency_ms,
            created_at=m.created_at,
        )
        for m in msgs
    ]


@router.post("/voice-financial-query", response_model=VoiceFinancialQueryResponse)
async def voice_financial_query(
    payload: VoiceFinancialQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    lyzr: LyzrClient = Depends(get_lyzr_client),
) -> VoiceFinancialQueryResponse:
    """Answer artisan/buyer voice or text financial Q&A using verified database state only.

    Note: The Lyzr Voice Agent (LiveKit) uses its knowledge base and cannot query SQLite directly,
    so the WeaveID backend fetches real DB figures first and optionally formats via Core Agent.
    AI recommendations can never release payments or alter ledger balances.
    """
    esc: EscrowAccount | None = None
    if payload.escrow_id is not None:
        esc = (
            db.query(EscrowAccount)
            .options(joinedload(EscrowAccount.milestones))
            .filter(EscrowAccount.id == payload.escrow_id)
            .first()
        )
        if esc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Escrow account not found")
        ord_row = db.get(Order, esc.order_id)
        if ord_row is not None:
            _authorize_chat_order(db, current_user, ord_row)
    elif payload.order_id is not None:
        ord_row = db.get(Order, payload.order_id)
        if ord_row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        _authorize_chat_order(db, current_user, ord_row)
        esc = (
            db.query(EscrowAccount)
            .options(joinedload(EscrowAccount.milestones))
            .filter(EscrowAccount.order_id == ord_row.id)
            .first()
        )
    else:
        q = db.query(EscrowAccount).options(joinedload(EscrowAccount.milestones))
        if current_user.role.name == "artisan":
            art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
            esc = q.filter(EscrowAccount.artisan_id == art.id).order_by(EscrowAccount.id.desc()).first() if art else None
        elif current_user.role.name == "buyer":
            bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
            esc = q.filter(EscrowAccount.buyer_profile_id == bp.id).order_by(EscrowAccount.id.desc()).first() if bp else None
        else:
            esc = q.order_by(EscrowAccount.id.desc()).first()

    if esc is None:
        summary: dict[str, object] = {"status": "NO_ESCROW_FOUND", "is_simulated": True}
        deterministic = "No simulated escrow account exists yet for this order or user."
    else:
        summary = _escrow_financial_snapshot(db, esc)
        next_m = next((m for m in summary["milestones"] if m["release_status"] == "UNRELEASED"), None)  # type: ignore[index]
        next_desc = (
            f"Next milestone: #{next_m['sequence']} ({next_m['name']}) for INR {next_m['amount_inr']:.2f} "
            f"[status: {next_m['status']}, required evidence: {next_m['required_evidence_type']}]."
            if next_m
            else "All artisan milestones have been settled."
        )
        deterministic = (
            f"Simulated Escrow #{esc.id} (status: {esc.status}): "
            f"Gross order INR {summary['total_order_amount_inr']:.2f}, "
            f"5% platform commission INR {summary['platform_commission_inr']:.2f}, "
            f"artisan entitlement INR {summary['artisan_entitlement_inr']:.2f}. "
            f"Funded: INR {summary['total_funded_inr']:.2f}; "
            f"Released to artisan: INR {summary['total_released_artisan_inr']:.2f}; "
            f"Held in escrow: INR {summary['remaining_balance_inr']:.2f}. "
            f"{next_desc}"
        )

    ai_used = False
    answer = deterministic
    if settings.lyzr_api_key and esc is not None:
        prompt = (
            "[WEAVEID REAL DB FINANCIAL SNAPSHOT - USE THESE EXACT NUMBERS ONLY; DO NOT INVENT BALANCES OR CLAIM TO RELEASE FUNDS]\n"
            f"{json.dumps(summary, ensure_ascii=False)}\n\n"
            f"Requested language: {payload.language}\n"
            f"User question: {payload.question}"
        )
        try:
            res = await lyzr.send_chat(
                user_identity=f"weaveid_voice_qa_{settings.resolved_instance_id}_u{current_user.id}",
                session_id=f"weaveid_finqa_{settings.resolved_instance_id}_{current_user.id}_{uuid.uuid4().hex[:8]}",
                message=prompt,
            )
            reply_txt = str(res.get("reply") or "").strip()
            if reply_txt:
                answer = reply_txt
                ai_used = True
        except Exception:
            answer = deterministic
            ai_used = False

    return VoiceFinancialQueryResponse(
        order_id=esc.order_id if esc else payload.order_id,
        escrow_id=esc.id if esc else payload.escrow_id,
        financial_summary=summary,
        answer=answer,
        ai_used=ai_used,
        disclaimer="Simulated escrow metrics from SQLite database. AI cannot authorize or execute payments.",
    )


@router.post("/analyze-image")
async def analyze_uploaded_clothing_image(
    file: UploadFile = File(...),
    question: str = Form("Identify textile characteristics, styling, and matching items."),
    language: str = Form("auto"),
    current_page: str | None = Form(None),
    catalogue_id: str | None = Form(None),
    product_id: int | None = Form(None),
    order_id: int | None = Form(None),
    escrow_id: int | None = Form(None),
    fingerprint_id: int | None = Form(None),
    verification_id: int | None = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    lyzr: LyzrClient = Depends(get_lyzr_client),
) -> dict[str, object]:
    """Validate an uploaded cloth photo, compute image properties, find related DB items, and ask Core Agent."""
    if not _chat_limiter.allow(f"chat_img:{current_user.id}"):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many image AI requests")

    raw = await file.read(settings.max_image_upload_bytes + 1)
    if not raw or len(raw) > settings.max_image_upload_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image empty or exceeds 5 MB limit")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            rgb = im.convert("RGB")
            w, h = rgb.size
            small = rgb.resize((32, 32))
            arr_px = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported or corrupted image file") from exc

    avg_r = round(sum(p[0] for p in arr_px) / len(arr_px))
    avg_g = round(sum(p[1] for p in arr_px) / len(arr_px))
    avg_b = round(sum(p[2] for p in arr_px) / len(arr_px))
    brightness = round((0.299 * avg_r + 0.587 * avg_g + 0.114 * avg_b), 1)
    if avg_r > avg_g + 25 and avg_r > avg_b + 25:
        color_hint = "warm crimson / maroon / terracotta tones"
    elif avg_b > avg_r + 20 and avg_b > avg_g + 10:
        color_hint = "indigo / blue tones"
    elif avg_g > avg_r + 15 and avg_g > avg_b + 15:
        color_hint = "green / natural leaf tones"
    elif brightness > 205:
        color_hint = "ivory / cream / light tones"
    else:
        color_hint = "mixed neutral / earth / woven tones"

    tokens = [t.strip().lower() for t in (question + " " + (file.filename or "")).replace("_", " ").replace("-", " ").split() if len(t.strip()) >= 3]
    cat_q = db.query(CatalogueItem)
    prod_q = db.query(Product).options(joinedload(Product.images)).filter(Product.is_deleted.is_(False), Product.listing_status == "published")
    suggested_cat = []
    suggested_prods = []
    for tok in tokens[:5]:
        pat = f"%{tok}%"
        for c in cat_q.filter(CatalogueItem.name.ilike(pat) | CatalogueItem.region.ilike(pat) | CatalogueItem.category.ilike(pat)).limit(4).all():
            if all(s["id"] != c.id for s in suggested_cat):
                suggested_cat.append({"id": c.id, "name": c.name, "region": c.region, "image_url": f"/{c.image_path.lstrip('/')}"})
        for p in prod_q.filter(Product.name.ilike(pat) | Product.textile_style.ilike(pat) | Product.fabric_material.ilike(pat) | Product.region.ilike(pat)).limit(4).all():
            if all(sp["id"] != p.id for sp in suggested_prods):
                pimg = f"/storage/product_images/{p.images[0].file_path.lstrip('/')}" if p.images else None
                suggested_prods.append({"id": p.id, "name": p.name, "textile_style": p.textile_style, "asking_price_paise": p.asking_price_paise, "image_url": pimg})

    if not suggested_cat:
        for c in cat_q.limit(4).all():
            suggested_cat.append({"id": c.id, "name": c.name, "region": c.region, "image_url": f"/{c.image_path.lstrip('/')}"})

    detected = {
        "filename": file.filename or "upload.jpg",
        "width": w,
        "height": h,
        "avg_rgb": [avg_r, avg_g, avg_b],
        "brightness_0_255": brightness,
        "dominant_color_hint": color_hint,
    }

    session_key = f"weaveid_img_{settings.resolved_instance_id}_{current_user.id}_{uuid.uuid4().hex[:10]}"
    sess = ConversationSession(
        session_key=session_key,
        user_id=current_user.id,
        channel="chat",
        agent_id=settings.lyzr_core_agent_id,
        language=language.strip() or "auto",
        status="active",
    )
    db.add(sess)
    db.flush()
    db.add(ConversationMessage(session_id=sess.id, role="user", content=f"[Uploaded Photo: {detected['filename']}] {question}"))

    assembled = build_structured_backend_context(
        db,
        current_user,
        current_page=current_page,
        catalogue_id=catalogue_id,
        product_id=product_id,
        order_id=order_id,
        escrow_id=escrow_id,
        fingerprint_id=fingerprint_id,
        verification_id=verification_id,
        message=question,
        execute_tools=False,
    )

    prompt = (
        f"{assembled.prompt_block}\n"
        "[FASTAPI IMAGE INSPECTION - NOTE: Voice Agent did NOT inspect raw pixels; Core Agent is advising using extracted visual telemetry + active page context + DB matches only. Never certify handloom authenticity from a photo.]\n"
        f"Image Telemetry: {json.dumps(detected)}\n"
        f"Matching Catalogue References: {json.dumps(suggested_cat[:4])}\n"
        f"Matching Live Artisan Listings: {json.dumps(suggested_prods[:4])}\n"
        f"Language: {language}\nQuestion: {question}"
    )
    reply = (
        f"Photo received ({w}x{h} px, {color_hint}). "
        f"Found {len(suggested_cat)} catalogue reference(s) and {len(suggested_prods)} artisan listing(s). "
        "Note: Visual photo analysis is advisory only and does not prove handloom origin."
    )
    lyzr_status: int | None = None
    latency_ms: int | None = None
    source_mode = "backend_fallback"
    try:
        res = await lyzr.send_chat(user_identity=f"weaveid_{settings.resolved_instance_id}_u{current_user.id}", session_id=session_key, message=prompt)
        lyzr_status = int(res.get("http_status") or 200)
        latency_ms = int(res.get("latency_ms") or 0)
        if str(res.get("reply") or "").strip():
            reply = str(res["reply"]).strip()
            source_mode = "live_lyzr_core"
    except Exception:
        pass

    db.add(ConversationMessage(session_id=sess.id, role="assistant", content=reply, http_status=lyzr_status or 200))
    db.commit()

    diag = record_diagnostic_event(
        user_id=current_user.id,
        user_role=current_user.role.name,
        agent_id=settings.lyzr_core_agent_id,
        channel="analyze_image",
        session_id=session_key,
        current_page=current_page,
        product_id=product_id,
        catalogue_id=catalogue_id,
        order_id=order_id,
        escrow_id=escrow_id,
        fingerprint_id=fingerprint_id,
        verification_id=verification_id,
        context_fields=assembled.context_fields,
        tools_called=["pillow_image_inspection", *assembled.tools_called],
        lyzr_http_status=lyzr_status,
        latency_ms=latency_ms,
        source_mode=source_mode,
    )

    return {
        "session_id": session_key,
        "reply": reply,
        "detected_properties": detected,
        "suggested_catalogue_items": suggested_cat[:6],
        "suggested_products": suggested_prods[:6],
        "context_label": assembled.context_label,
        "context_fields": assembled.context_fields,
        "correlation_id": str(diag["correlation_id"]),
        "vision_note": "Processed via FastAPI image inspection and Core Agent context; Voice Agent does not directly see uploaded photos.",
    }
