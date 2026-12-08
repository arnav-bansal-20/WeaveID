"""Reusable WeaveID business rule validators (integer paise precision)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING

VALID_APPROVAL_STATUSES = frozenset(
    {"PENDING_APPROVAL", "APPROVED", "REJECTED", "EXPIRED", "CANCELLED", "EXECUTED"}
)


def compute_minimum_permitted_price_paise(
    asking_price_paise: int,
    minimum_acceptable_price_paise: int,
    max_discount_pct: Decimal | int | float,
) -> int:
    """Return max(artisan floor, asking_price * (1 - max_discount_pct / 100)), rounded up to integer paise."""
    if asking_price_paise <= 0 or minimum_acceptable_price_paise <= 0:
        raise ValueError("Prices must be positive integers in paise")
    discount = Decimal(str(max_discount_pct))
    if discount < Decimal("0") or discount > Decimal("100"):
        raise ValueError("Discount percentage must be between 0 and 100")
    discounted = (
        Decimal(asking_price_paise) * (Decimal("100") - discount) / Decimal("100")
    ).to_integral_value(rounding=ROUND_CEILING)
    return max(minimum_acceptable_price_paise, int(discounted))


def validate_offer_price(
    offered_unit_price_paise: int,
    asking_price_paise: int,
    minimum_acceptable_price_paise: int,
    max_discount_pct: Decimal | int | float,
) -> tuple[bool, int]:
    """Check whether an offer meets or exceeds the minimum permitted selling price."""
    min_permitted = compute_minimum_permitted_price_paise(
        asking_price_paise=asking_price_paise,
        minimum_acceptable_price_paise=minimum_acceptable_price_paise,
        max_discount_pct=max_discount_pct,
    )
    return offered_unit_price_paise >= min_permitted, min_permitted


def validate_stock_availability(requested_quantity: int, available_stock: int, reserved_stock: int = 0) -> None:
    """Reject invalid or over-committed inventory requests."""
    if requested_quantity <= 0:
        raise ValueError("Requested quantity must be at least 1")
    uncommitted = available_stock - reserved_stock
    if requested_quantity > uncommitted:
        raise ValueError(
            f"Requested quantity ({requested_quantity}) exceeds available uncommitted stock ({max(0, uncommitted)})"
        )


def validate_listing_publication(
    has_explicit_backend_approval: bool,
    approval_status: str | None = None,
) -> None:
    """Prevent AI-only or unapproved publication of product listings."""
    if not has_explicit_backend_approval or approval_status != "APPROVED":
        raise PermissionError("Explicit authenticated artisan approval is required before publishing a listing")


def validate_approval_execution(
    approval_status: str,
    approving_user_id: int,
    acting_user_id: int,
    expires_at: datetime | None = None,
) -> None:
    """Verify an approval record before executing a binding action."""
    if approval_status not in VALID_APPROVAL_STATUSES:
        raise ValueError(f"Unsupported approval status: {approval_status}")
    if approving_user_id != acting_user_id:
        raise PermissionError("Approval record belongs to a different user")
    if expires_at is not None and expires_at < datetime.now(timezone.utc):
        raise ValueError("Approval request has expired")
    if approval_status != "APPROVED":
        raise PermissionError(f"Approval status must be APPROVED before execution (current: {approval_status})")
