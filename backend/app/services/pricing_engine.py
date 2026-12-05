"""Reusable financial and pricing engine using integer paise precision."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from app.services.business_rules import compute_minimum_permitted_price_paise


@dataclass(frozen=True)
class PricingBreakdown:
    unit_price_paise: int
    quantity: int
    gross_sales_paise: int
    commission_rate_bps: int
    platform_commission_paise: int
    estimated_artisan_net_receipt_paise: int
    total_production_cost_paise: int
    estimated_artisan_profit_paise: int
    discount_amount_paise: int
    minimum_permitted_unit_price_paise: int
    is_within_permitted_range: bool
    commission_note: str = "Configurable demonstration platform commission rate (estimates are not settled funds)."


def calculate_pricing_breakdown(
    *,
    unit_price_paise: int,
    quantity: int,
    production_cost_paise: int,
    asking_price_paise: int,
    minimum_acceptable_price_paise: int,
    max_discount_pct: Decimal | int | float,
    commission_rate_bps: int = 500,
) -> PricingBreakdown:
    """Compute exact paise financial breakdown without floating-point rounding drift."""
    if unit_price_paise <= 0:
        raise ValueError("unit_price_paise must be positive")
    if quantity <= 0:
        raise ValueError("quantity must be at least 1")
    if production_cost_paise < 0:
        raise ValueError("production_cost_paise cannot be negative")
    if commission_rate_bps < 0 or commission_rate_bps >= 10000:
        raise ValueError("commission_rate_bps must be between 0 and 9999")

    min_permitted = compute_minimum_permitted_price_paise(
        asking_price_paise=asking_price_paise,
        minimum_acceptable_price_paise=minimum_acceptable_price_paise,
        max_discount_pct=max_discount_pct,
    )

    gross = unit_price_paise * quantity
    commission = int(
        (Decimal(gross) * Decimal(commission_rate_bps) / Decimal(10000)).to_integral_value(
            rounding=ROUND_HALF_UP
        )
    )
    net_receipt = gross - commission
    total_cost = production_cost_paise * quantity
    profit = net_receipt - total_cost
    discount_amt = max(0, (asking_price_paise - unit_price_paise) * quantity)

    return PricingBreakdown(
        unit_price_paise=unit_price_paise,
        quantity=quantity,
        gross_sales_paise=gross,
        commission_rate_bps=commission_rate_bps,
        platform_commission_paise=commission,
        estimated_artisan_net_receipt_paise=net_receipt,
        total_production_cost_paise=total_cost,
        estimated_artisan_profit_paise=profit,
        discount_amount_paise=discount_amt,
        minimum_permitted_unit_price_paise=min_permitted,
        is_within_permitted_range=unit_price_paise >= min_permitted,
    )
