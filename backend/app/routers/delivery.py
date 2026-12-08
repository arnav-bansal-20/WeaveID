"""Order dispatch, delivery receipt, fabric verification binding, and acceptance routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models.escrow import EscrowAccount, OrderDelivery
from app.models.marketplace import Order
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.routers.fingerprints import get_fingerprint_engine
from app.schemas.escrow import (
    AcceptDeliveryRequest,
    DeliveryVerificationResponse,
    DispatchOrderRequest,
    OrderDeliveryResponse,
)
from app.security.deps import get_current_user
from app.services.delivery_service import (
    accept_delivery,
    confirm_delivery_receipt,
    dispatch_order_with_fingerprint,
    verify_delivery_fabric,
)
from app.services.fingerprint_service import FabricFingerprintEngine

router = APIRouter(prefix="/api/orders", tags=["delivery"])


def _authorize_order_participant(db: Session, user: User, order: Order) -> str:
    if user.role.name == "admin":
        return "admin"
    art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == user.id).first()
    if art is not None and order.artisan_id == art.id:
        return "artisan"
    bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
    if bp is not None and order.buyer_profile_id == bp.id:
        return "buyer"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this order")


def _delivery_to_schema(d: OrderDelivery) -> OrderDeliveryResponse:
    return OrderDeliveryResponse(
        id=d.id,
        order_id=d.order_id,
        registered_fingerprint_id=d.registered_fingerprint_id,
        fingerprint_locked=d.fingerprint_locked,
        dispatched_by_user_id=d.dispatched_by_user_id,
        dispatch_date=d.dispatch_date,
        shipping_reference=d.shipping_reference,
        courier_name=d.courier_name,
        expected_delivery_date=d.expected_delivery_date,
        final_product_evidence_note=d.final_product_evidence_note,
        receipt_confirmed=d.receipt_confirmed,
        receipt_confirmed_by_user_id=d.receipt_confirmed_by_user_id,
        receipt_confirmed_at=d.receipt_confirmed_at,
        latest_verification_id=d.latest_verification_id,
        verification_status=d.verification_status,
        manual_review_outcome=d.manual_review_outcome,
        manual_review_note=d.manual_review_note,
        delivery_accepted=d.delivery_accepted,
        delivery_accepted_by_user_id=d.delivery_accepted_by_user_id,
        delivery_accepted_at=d.delivery_accepted_at,
        created_at=d.created_at,
        updated_at=d.updated_at,
    )


@router.post("/{order_id}/dispatch", response_model=OrderDeliveryResponse)
def dispatch_order(
    order_id: int,
    payload: DispatchOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDeliveryResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    actor_kind = _authorize_order_participant(db, current_user, order)
    if actor_kind not in ("artisan", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only artisan or admin may dispatch order")
    delivery = dispatch_order_with_fingerprint(
        db,
        order=order,
        actor_user=current_user,
        shipping_reference=payload.shipping_reference,
        courier_name=payload.courier_name,
        expected_delivery_date=payload.expected_delivery_date,
        final_product_evidence_note=payload.final_product_evidence_note,
        fingerprint_id=payload.fingerprint_id,
    )
    return _delivery_to_schema(delivery)


@router.post("/{order_id}/delivery/confirm-receipt", response_model=OrderDeliveryResponse)
def confirm_order_receipt(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDeliveryResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    actor_kind = _authorize_order_participant(db, current_user, order)
    if actor_kind not in ("buyer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the buyer or admin may confirm delivery receipt",
        )
    delivery = confirm_delivery_receipt(db, order=order, actor_user=current_user)
    return _delivery_to_schema(delivery)


@router.post("/{order_id}/delivery/verify", response_model=DeliveryVerificationResponse)
async def verify_order_delivery_fabric(
    order_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    fp_engine: FabricFingerprintEngine = Depends(get_fingerprint_engine),
) -> DeliveryVerificationResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    actor_kind = _authorize_order_participant(db, current_user, order)
    if actor_kind not in ("buyer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only buyer or admin may run delivery fabric verification",
        )
    max_bytes = settings.max_image_upload_bytes
    raw = await file.read(max_bytes + 1)
    if not raw or len(raw) > max_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification file empty or exceeds limit")

    delivery, ver = verify_delivery_fabric(
        db,
        order=order,
        actor_user=current_user,
        raw_bytes=raw,
        filename=file.filename,
        fp_engine=fp_engine,
    )
    esc = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    return DeliveryVerificationResponse(
        delivery=_delivery_to_schema(delivery),
        verification_id=ver.id,
        outcome=ver.outcome,
        quality_status=ver.quality_status,
        exact_duplicate=ver.exact_duplicate,
        similarity_score=float(ver.similarity_score) if ver.similarity_score is not None else None,
        decision_explanation=ver.decision_explanation,
        recommended_next_action=ver.recommended_next_action,
        sift_match_count=ver.sift_match_count,
        orb_match_count=ver.orb_match_count,
        ransac_inlier_count=ver.ransac_inlier_count,
        dinov2_similarity=ver.dinov2_similarity,
        escrow_status=esc.status if esc else None,
    )


@router.post("/{order_id}/delivery/accept", response_model=OrderDeliveryResponse)
def accept_order_delivery(
    order_id: int,
    payload: AcceptDeliveryRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDeliveryResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    actor_kind = _authorize_order_participant(db, current_user, order)
    if actor_kind not in ("buyer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only buyer or admin may accept delivery",
        )
    delivery = accept_delivery(
        db,
        order=order,
        actor_user=current_user,
        manual_review_approved=payload.manual_review_approved if payload else False,
        manual_review_note=payload.manual_review_note if payload else "",
    )
    return _delivery_to_schema(delivery)


@router.get("/{order_id}/delivery", response_model=OrderDeliveryResponse)
def get_order_delivery(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDeliveryResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order_participant(db, current_user, order)
    delivery = db.query(OrderDelivery).filter(OrderDelivery.order_id == order.id).first()
    if delivery is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery record not found for this order")
    return _delivery_to_schema(delivery)
