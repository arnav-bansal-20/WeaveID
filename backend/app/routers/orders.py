"""Order management routes with approval-gated confirmation and atomic inventory control."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database import get_db
from app.models.escrow import EscrowAccount, OrderDelivery
from app.models.marketplace import Order, OrderEvent, Product, ProductImage
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.schemas.business import (
    ApprovalCardResponse,
    OrderAcceptSimulatedRequest,
    OrderCancelRequest,
    OrderCreateRequest,
    OrderEventResponse,
    OrderResponse,
)
from app.security.deps import get_current_user
from app.services.order_engine import (
    cancel_order_and_release_inventory,
    create_order_draft,
    request_order_confirmation_approval,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _order_to_schema(o: Order, db: Session | None = None) -> OrderResponse:
    item = o.items[0]
    product_name = None
    product_image_url = None
    escrow_id = None
    escrow_status = None
    delivery_status = None
    verification_status = None
    registered_fingerprint_id = None
    if db is not None:
        prod = db.get(Product, item.product_id)
        if prod is not None:
            product_name = prod.name
            img = (
                db.query(ProductImage)
                .filter(ProductImage.product_id == prod.id)
                .order_by(ProductImage.is_primary.desc(), ProductImage.id.asc())
                .first()
            )
            if img is not None:
                product_image_url = f"/storage/product_images/{img.file_path.lstrip('/')}"
        esc = db.query(EscrowAccount).filter(EscrowAccount.order_id == o.id).first()
        if esc is not None:
            escrow_id = esc.id
            escrow_status = esc.status
        deliv = db.query(OrderDelivery).filter(OrderDelivery.order_id == o.id).first()
        if deliv is not None:
            verification_status = deliv.verification_status
            registered_fingerprint_id = deliv.registered_fingerprint_id
            delivery_status = (
                "ACCEPTED"
                if deliv.delivery_accepted
                else ("RECEIPT_CONFIRMED" if deliv.receipt_confirmed else "DISPATCHED")
            )
    return OrderResponse(
        id=o.id,
        order_code=o.order_code,
        artisan_id=o.artisan_id,
        buyer_profile_id=o.buyer_profile_id,
        product_id=item.product_id,
        order_item_id=item.id,
        quantity=item.quantity,
        agreed_unit_price_paise=item.unit_price_paise,
        total_value_paise=o.total_amount_paise,
        commission_rate_bps=o.commission_rate_bps,
        commission_amount_paise=o.commission_amount_paise,
        estimated_net_receipt_paise=o.estimated_net_receipt_paise,
        approval_id=o.approval_request_id,
        negotiation_id=o.negotiation_id,
        offer_id=o.offer_id,
        buyer_accepted=o.buyer_accepted,
        buyer_acceptance_type=o.buyer_acceptance_type,
        status=o.status,
        is_simulated=o.is_simulated,
        created_at=o.created_at,
        updated_at=o.updated_at,
        product_name=product_name,
        product_image_url=product_image_url,
        escrow_id=escrow_id,
        escrow_status=escrow_status,
        delivery_status=delivery_status,
        verification_status=verification_status,
        registered_fingerprint_id=registered_fingerprint_id,
    )


def _authorize_order(db: Session, user: User, order: Order) -> str:
    if user.role.name == "admin":
        return "admin"
    art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == user.id).first()
    if art is not None and order.artisan_id == art.id:
        return "artisan"
    bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
    if bp is not None and order.buyer_profile_id == bp.id:
        return "buyer"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this order")


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OrderResponse:
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan), joinedload(Product.inventory))
        .filter(Product.id == payload.product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    role = current_user.role.name
    if role == "buyer":
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if bp is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer profile not found")
        if prod.listing_status != "published":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Listing is not published")
    elif role in ("artisan", "admin"):
        if role == "artisan" and prod.artisan.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this product")
        if payload.buyer_profile_id is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="buyer_profile_id is required")
        bp = db.get(BuyerProfile, payload.buyer_profile_id)
        if bp is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer profile not found")
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized role")

    order = create_order_draft(
        db,
        product=prod,
        buyer_profile=bp,
        quantity=payload.quantity,
        unit_price_paise=payload.unit_price_paise,
        commission_rate_bps=settings.default_commission_bps,
        actor_user_id=current_user.id,
        negotiation_id=payload.negotiation_id,
        offer_id=payload.offer_id,
        simulated_buyer_accepted=payload.simulated_buyer_accepted,
    )
    return _order_to_schema(order, db)


@router.get("", response_model=list[OrderResponse])
def list_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderResponse]:
    q = db.query(Order).options(joinedload(Order.items))
    if current_user.role.name == "admin":
        rows = q.order_by(Order.id.desc()).all()
    elif current_user.role.name == "artisan":
        art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if art is None:
            return []
        rows = q.filter(Order.artisan_id == art.id).order_by(Order.id.desc()).all()
    elif current_user.role.name == "buyer":
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if bp is None:
            return []
        rows = q.filter(Order.buyer_profile_id == bp.id).order_by(Order.id.desc()).all()
    else:
        return []
    return [_order_to_schema(o, db) for o in rows]


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order(db, current_user, order)
    return _order_to_schema(order, db)


@router.post("/{order_id}/accept", response_model=OrderResponse)
def accept_real_buyer_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.is_simulated:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Use /accept-simulated for simulated buyer orders",
        )
    role = _authorize_order(db, current_user, order)
    if role != "buyer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the authenticated buyer may accept terms")
    order.buyer_accepted = True
    order.buyer_acceptance_type = "authenticated_buyer"
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=current_user.id,
            from_status=order.status,
            to_status=order.status,
            note="Authenticated buyer accepted order terms.",
            is_simulated=False,
        )
    )
    db.commit()
    db.refresh(order)
    return _order_to_schema(order, db)


@router.post("/{order_id}/accept-simulated", response_model=OrderResponse)
def accept_simulated_buyer_order(
    order_id: int,
    payload: OrderAcceptSimulatedRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if not order.is_simulated:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Simulated acceptance applies only to simulated orders")
    role = _authorize_order(db, current_user, order)
    if role not in ("artisan", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    order.buyer_accepted = True
    order.buyer_acceptance_type = "simulated_buyer_acceptance"
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=current_user.id,
            from_status=order.status,
            to_status=order.status,
            note=f"[SIMULATED] {payload.note.strip()}",
            is_simulated=True,
        )
    )
    db.commit()
    db.refresh(order)
    return _order_to_schema(order, db)


@router.post("/{order_id}/request-confirmation", response_model=ApprovalCardResponse, status_code=status.HTTP_201_CREATED)
def request_order_confirmation(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApprovalCardResponse:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order(db, current_user, order)
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan))
        .filter(Product.id == order.items[0].product_id)
        .first()
    )
    req = request_order_confirmation_approval(
        db,
        order=order,
        product=prod,
        requesting_user_id=current_user.id,
        expires_hours=settings.approval_expiry_hours,
    )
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


@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(
    order_id: int,
    payload: OrderCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order = db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order(db, current_user, order)
    updated = cancel_order_and_release_inventory(
        db, order=order, actor_user_id=current_user.id, reason=payload.reason
    )
    return _order_to_schema(updated, db)


@router.get("/{order_id}/history", response_model=list[OrderEventResponse])
def get_order_history(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderEventResponse]:
    order = db.query(Order).options(joinedload(Order.events)).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _authorize_order(db, current_user, order)
    return [
        OrderEventResponse(
            id=e.id,
            from_status=e.from_status,
            to_status=e.to_status,
            note=e.note,
            is_simulated=e.is_simulated,
            created_at=e.created_at,
        )
        for e in sorted(order.events, key=lambda x: x.id)
    ]
