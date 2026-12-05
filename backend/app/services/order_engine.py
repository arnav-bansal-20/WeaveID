"""Order state machine and atomic inventory reservation/release service."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload

from app.models.ai_approval import ApprovalRequest
from app.models.marketplace import Negotiation, NegotiationOffer, Order, OrderEvent, OrderItem, Product, ProductInventory
from app.models.user import BuyerProfile
from app.services.approval_engine import create_approval_request
from app.services.business_rules import compute_minimum_permitted_price_paise
from app.services.pricing_engine import calculate_pricing_breakdown

ORDER_TRANSITIONS: dict[str, set[str]] = {
    "DRAFT": {"PENDING_APPROVAL", "CANCELLED"},
    "PENDING_APPROVAL": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"AWAITING_ESCROW", "IN_PRODUCTION", "CANCELLED"},
    "AWAITING_ESCROW": {"IN_PRODUCTION", "CANCELLED"},
    "IN_PRODUCTION": {"READY_FOR_DISPATCH", "DISPUTED"},
    "READY_FOR_DISPATCH": {"DISPATCHED", "DISPUTED"},
    "DISPATCHED": {"DELIVERED", "DISPUTED"},
    "DELIVERED": {"COMPLETED", "DISPUTED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
    "DISPUTED": set(),
}


def validate_order_transition(current_status: str, target_status: str) -> None:
    allowed = ORDER_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid order transition from '{current_status}' to '{target_status}'",
        )


def create_order_draft(
    db: Session,
    *,
    product: Product,
    buyer_profile: BuyerProfile,
    quantity: int,
    unit_price_paise: int,
    commission_rate_bps: int,
    actor_user_id: int,
    negotiation_id: int | None = None,
    offer_id: int | None = None,
    simulated_buyer_accepted: bool = False,
) -> Order:
    min_perm = compute_minimum_permitted_price_paise(
        product.asking_price_paise, product.minimum_acceptable_price_paise, product.max_discount_pct
    )
    if unit_price_paise < min_perm:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Order unit price cannot be below the permitted minimum price",
        )

    inv = db.query(ProductInventory).filter(ProductInventory.product_id == product.id).first()
    avail = inv.available_stock if inv else 0
    if quantity > avail:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Requested quantity ({quantity}) exceeds available stock ({avail})",
        )

    if negotiation_id is not None:
        neg = db.get(Negotiation, negotiation_id)
        if neg is None or neg.product_id != product.id or neg.buyer_profile_id != buyer_profile.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Matching negotiation not found")
    if offer_id is not None:
        off = db.get(NegotiationOffer, offer_id)
        if off is None or off.product_id != product.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated offer not found")

    bd = calculate_pricing_breakdown(
        unit_price_paise=unit_price_paise,
        quantity=quantity,
        production_cost_paise=product.production_cost_paise,
        asking_price_paise=product.asking_price_paise,
        minimum_acceptable_price_paise=product.minimum_acceptable_price_paise,
        max_discount_pct=product.max_discount_pct,
        commission_rate_bps=commission_rate_bps,
    )

    is_sim = buyer_profile.is_simulated
    if is_sim:
        buyer_accepted = simulated_buyer_accepted
        acceptance_type = "simulated_buyer_acceptance" if simulated_buyer_accepted else "pending"
    else:
        # Real buyer creating or accepting the order
        buyer_accepted = buyer_profile.user_id == actor_user_id
        acceptance_type = "authenticated_buyer" if buyer_accepted else "pending"

    order = Order(
        order_code=f"WVID-{uuid.uuid4().hex[:8].upper()}",
        buyer_profile_id=buyer_profile.id,
        artisan_id=product.artisan_id,
        negotiation_id=negotiation_id,
        offer_id=offer_id,
        total_amount_paise=bd.gross_sales_paise,
        commission_rate_bps=bd.commission_rate_bps,
        commission_amount_paise=bd.platform_commission_paise,
        estimated_net_receipt_paise=bd.estimated_artisan_net_receipt_paise,
        buyer_accepted=buyer_accepted,
        buyer_acceptance_type=acceptance_type,
        status="DRAFT",
        is_simulated=is_sim,
    )
    db.add(order)
    db.flush()

    db.add(
        OrderItem(
            order_id=order.id,
            product_id=product.id,
            quantity=quantity,
            unit_price_paise=unit_price_paise,
            line_total_paise=bd.gross_sales_paise,
        )
    )
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=actor_user_id,
            from_status="",
            to_status="DRAFT",
            note=f"Order created (simulated={is_sim}, buyer_acceptance={acceptance_type}).",
            is_simulated=is_sim,
        )
    )
    db.commit()
    return (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.events))
        .filter(Order.id == order.id)
        .first()
    )


def request_order_confirmation_approval(
    db: Session,
    *,
    order: Order,
    product: Product,
    requesting_user_id: int,
    expires_hours: int = 24,
) -> ApprovalRequest:
    validate_order_transition(order.status, "PENDING_APPROVAL")
    if not order.buyer_accepted:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order requires authenticated buyer acceptance or explicit simulated buyer acceptance before confirmation",
        )
    item = order.items[0]
    req = create_approval_request(
        db,
        requesting_user_id=requesting_user_id,
        approving_user_id=product.artisan.user_id,
        proposed_action="order_confirmation",
        product_id=item.product_id,
        buyer_profile_id=order.buyer_profile_id,
        negotiation_id=order.negotiation_id,
        offer_id=order.offer_id,
        quantity=item.quantity,
        unit_price_paise=item.unit_price_paise,
        total_value_paise=order.total_amount_paise,
        conditions=f"order_code={order.order_code};simulated={order.is_simulated}",
        summary=f"Confirm order {order.order_code} for {item.quantity} units at INR {item.unit_price_paise/100:.2f}",
        expires_hours=expires_hours,
    )
    order.approval_request_id = req.id
    order.status = "PENDING_APPROVAL"
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=requesting_user_id,
            from_status="DRAFT",
            to_status="PENDING_APPROVAL",
            note=f"Confirmation approval requested (approval_id={req.id}).",
            is_simulated=order.is_simulated,
        )
    )
    db.commit()
    db.refresh(req)
    return req


def cancel_order_and_release_inventory(
    db: Session,
    *,
    order: Order,
    actor_user_id: int,
    reason: str,
) -> Order:
    prev_status = order.status
    validate_order_transition(prev_status, "CANCELLED")

    from app.models.escrow import EscrowAccount
    from app.services.ledger_service import append_ledger_event

    escrow = db.query(EscrowAccount).filter(EscrowAccount.order_id == order.id).first()
    if escrow is not None:
        if escrow.total_funded_paise > 0 and escrow.status not in ("CANCELLED", "REFUNDED"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Funded escrow cannot be cancelled directly; use dispute or refund workflow",
            )
        if escrow.status in ("CREATED", "AWAITING_FUNDING"):
            escrow.status = "CANCELLED"
            escrow.record_version += 1
            for m in escrow.milestones:
                if m.release_status == "UNRELEASED":
                    m.status = "CANCELLED"
            append_ledger_event(
                db,
                escrow=escrow,
                event_type="ESCROW_CANCELLED",
                actor_user_id=actor_user_id,
                actor_role="participant",
                amount_paise=0,
                previous_balance_paise=escrow.remaining_balance_paise,
                new_balance_paise=escrow.remaining_balance_paise,
                payload={"reason": reason or "Order cancelled before escrow funding"},
            )

    if prev_status in ("CONFIRMED", "AWAITING_ESCROW"):
        for item in order.items:
            db.execute(
                update(ProductInventory)
                .where(
                    ProductInventory.product_id == item.product_id,
                    ProductInventory.reserved_stock >= item.quantity,
                )
                .values(
                    available_stock=ProductInventory.available_stock + item.quantity,
                    reserved_stock=ProductInventory.reserved_stock - item.quantity,
                )
            )

    if order.approval_request_id:
        app_req = db.get(ApprovalRequest, order.approval_request_id)
        if app_req and app_req.status == "PENDING_APPROVAL":
            app_req.status = "CANCELLED"
            app_req.decision_reason = reason

    order.status = "CANCELLED"
    db.add(
        OrderEvent(
            order_id=order.id,
            actor_user_id=actor_user_id,
            from_status=prev_status,
            to_status="CANCELLED",
            note=reason or "Order cancelled",
            is_simulated=order.is_simulated,
        )
    )
    db.commit()
    db.refresh(order)
    return order
