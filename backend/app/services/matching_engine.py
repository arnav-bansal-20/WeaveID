"""Deterministic database-backed buyer matching & 100-point compatibility scoring engine."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session, joinedload

from app.models.marketplace import BuyerMatch, BuyerRequirement, Product
from app.models.user import BuyerProfile
from app.services.business_rules import compute_minimum_permitted_price_paise

CATEGORY_KEYWORDS = {
    "saree": ("saree", "sari"),
    "kurta": ("kurta", "panjabi"),
    "kurti": ("kurti",),
    "lehenga": ("lehenga", "ghagra"),
    "shawl": ("shawl", "stole"),
    "dupatta": ("dupatta", "odhni"),
    "dhoti": ("dhoti", "mundu", "veshti"),
    "mekhela chador": ("mekhela", "mekhela chador"),
    "sherwani": ("sherwani",),
    "salwar kameez": ("salwar", "patiala"),
    "shirt": ("shirt",),
}

STYLE_SYNONYMS = {
    "kanjivaram": {"kanjivaram", "kanjeevaram", "kanchipuram"},
    "banarasi": {"banarasi", "banarsi"},
    "sambalpuri ikat": {"sambalpuri ikat", "sambalpuri"},
    "pochampally ikat": {"pochampally ikat", "pochampally"},
    "patola": {"patola", "patan patola"},
    "bandhani": {"bandhani", "bandhej"},
    "paithani": {"paithani"},
    "baluchari": {"baluchari"},
    "mysore silk": {"mysore silk", "mysore"},
    "kasavu": {"kasavu"},
    "chikankari": {"chikankari", "lucknowi chikankari"},
    "phulkari": {"phulkari"},
    "muga silk": {"muga", "muga silk"},
    "tussar": {"tussar", "tasar"},
}

GENERIC_STYLE_PREFIXES = (
    "everyday",
    "women cotton",
    "men cotton",
    "women printed",
    "women block print",
    "women kurta palazzo",
    "men festive",
    "handloom cotton",
    "bridal",
    "festive",
)


@dataclass
class MatchEvaluation:
    buyer_profile: BuyerProfile
    requirement: BuyerRequirement
    eligibility_status: str  # FULLY_ELIGIBLE | PARTIAL_QUANTITY_MATCH | CONDITIONAL_MATCH | INELIGIBLE
    compatibility_score: int
    score_product: int
    score_fabric: int
    score_price: int
    score_quantity: int
    score_manufacturing: int
    proposed_quantity: int
    proposed_unit_price_paise: int | None
    estimated_order_value_paise: int | None
    rationale: str
    conditional_requirements: str


def _normalize_text(val: str) -> str:
    return " ".join(val.strip().lower().split())


def _extract_category(text: str) -> str:
    low = _normalize_text(text)
    for canonical, kws in CATEGORY_KEYWORDS.items():
        if any(kw in low for kw in kws):
            return canonical
    return low


def _extract_style_tokens(text: str) -> set[str]:
    low = _normalize_text(text)
    matched: set[str] = set()
    for canonical, syns in STYLE_SYNONYMS.items():
        if any(s in low for s in syns):
            matched.add(canonical)
    return matched


def _product_matches_requirement(product: Product, req: BuyerRequirement) -> tuple[bool, str]:
    req_raw = _normalize_text(req.product_category)
    if req_raw in ("", "any"):
        return True, "Buyer accepts any product category"

    prod_cat = _extract_category(product.clothing_category or product.name)
    req_cat = _extract_category(req.product_category)
    if prod_cat != req_cat:
        return False, f"Category mismatch (product='{prod_cat}', requested='{req_cat}')"

    # Check explicit textile style when buyer specifies a heritage/regional style
    req_styles = _extract_style_tokens(f"{req.product_category} {req.textile_style}")
    prod_styles = _extract_style_tokens(f"{product.textile_style} {product.name}")

    if req_styles:
        if not (req_styles & prod_styles):
            return False, f"Textile style mismatch (product={sorted(prod_styles) or [product.textile_style]}, requested={sorted(req_styles)})"
        return True, f"Exact category ({prod_cat}) and textile style ({sorted(req_styles)[0]}) match"

    # Generic request like "everyday saree" or "women cotton kurta"
    if any(req_raw.startswith(p) for p in GENERIC_STYLE_PREFIXES):
        return True, f"Category '{prod_cat}' matches generic request '{req.product_category}'"

    # Specific non-synonym style check
    req_style_norm = _normalize_text(req.textile_style)
    prod_style_norm = _normalize_text(product.textile_style)
    if req_style_norm not in ("", "any", req_raw) and req_style_norm not in prod_style_norm and req_style_norm not in _normalize_text(product.name):
        return False, f"Style '{req.textile_style}' does not match '{product.textile_style}'"

    return True, f"Category '{prod_cat}' matches '{req.product_category}'"


def _fabric_matches(product_fabric: str, req_fabric: str) -> tuple[bool, str]:
    pf = _normalize_text(product_fabric)
    rf = _normalize_text(req_fabric)
    if rf in ("", "any"):
        return True, "Buyer has no fabric restriction"
    if pf == rf:
        return True, f"Exact fabric match ({pf})"
    # Never silently substitute pure vs blended unless buyer requested blend and product is explicit blend
    if rf == "silk blend" and pf in ("silk blend", "blended fabrics", "silk"):
        return True, f"Product fabric '{pf}' compatible with '{rf}'"
    return False, f"Fabric mismatch (product='{pf}', requested='{rf}')"


def evaluate_buyer_against_product(
    *,
    product: Product,
    available_stock: int,
    buyer_profile: BuyerProfile,
    req: BuyerRequirement,
) -> MatchEvaluation:
    """Apply hard eligibility checks first, then compute transparent 100-point compatibility score."""
    reasons: list[str] = []
    conditions: list[str] = []

    if not req.is_active or buyer_profile.status in ("inactive", "disabled"):
        return MatchEvaluation(
            buyer_profile=buyer_profile,
            requirement=req,
            eligibility_status="INELIGIBLE",
            compatibility_score=0,
            score_product=0,
            score_fabric=0,
            score_price=0,
            score_quantity=0,
            score_manufacturing=0,
            proposed_quantity=0,
            proposed_unit_price_paise=None,
            estimated_order_value_paise=None,
            rationale="Buyer profile or requirement is inactive.",
            conditional_requirements="",
        )

    cat_ok, cat_reason = _product_matches_requirement(product, req)
    reasons.append(cat_reason)
    if not cat_ok:
        return MatchEvaluation(
            buyer_profile=buyer_profile,
            requirement=req,
            eligibility_status="INELIGIBLE",
            compatibility_score=0,
            score_product=0,
            score_fabric=0,
            score_price=0,
            score_quantity=0,
            score_manufacturing=0,
            proposed_quantity=0,
            proposed_unit_price_paise=None,
            estimated_order_value_paise=None,
            rationale="; ".join(reasons),
            conditional_requirements="",
        )

    fab_ok, fab_reason = _fabric_matches(product.fabric_material, req.fabric_preference)
    reasons.append(fab_reason)
    if not fab_ok:
        return MatchEvaluation(
            buyer_profile=buyer_profile,
            requirement=req,
            eligibility_status="INELIGIBLE",
            compatibility_score=0,
            score_product=0,
            score_fabric=0,
            score_price=0,
            score_quantity=0,
            score_manufacturing=0,
            proposed_quantity=0,
            proposed_unit_price_paise=None,
            estimated_order_value_paise=None,
            rationale="; ".join(reasons),
            conditional_requirements="",
        )

    # Stock & quantity check
    if available_stock <= 0 or req.quantity_min > available_stock:
        reasons.append(
            f"Minimum required quantity ({req.quantity_min}) exceeds available stock ({available_stock})."
        )
        return MatchEvaluation(
            buyer_profile=buyer_profile,
            requirement=req,
            eligibility_status="INELIGIBLE",
            compatibility_score=0,
            score_product=0,
            score_fabric=0,
            score_price=0,
            score_quantity=0,
            score_manufacturing=0,
            proposed_quantity=0,
            proposed_unit_price_paise=None,
            estimated_order_value_paise=None,
            rationale="; ".join(reasons),
            conditional_requirements="",
        )

    proposed_qty = min(available_stock, req.quantity_max)
    is_full_lot = req.quantity_min <= available_stock <= req.quantity_max
    if is_full_lot:
        qty_score = 15
        reasons.append(f"Full available stock ({available_stock}) fits buyer range {req.quantity_min}-{req.quantity_max}.")
    else:
        qty_score = 5
        reasons.append(
            f"Partial-quantity match: buyer max ({req.quantity_max}) < available stock ({available_stock}); proposed {proposed_qty} units."
        )

    # Pricing compatibility (never reveal confidential minimum price in buyer-facing output)
    min_permitted = compute_minimum_permitted_price_paise(
        asking_price_paise=product.asking_price_paise,
        minimum_acceptable_price_paise=product.minimum_acceptable_price_paise,
        max_discount_pct=product.max_discount_pct,
    )
    if req.budget_max_paise < min_permitted:
        reasons.append("Buyer maximum budget falls below the product's permitted selling range.")
        return MatchEvaluation(
            buyer_profile=buyer_profile,
            requirement=req,
            eligibility_status="INELIGIBLE",
            compatibility_score=0,
            score_product=0,
            score_fabric=0,
            score_price=0,
            score_quantity=0,
            score_manufacturing=0,
            proposed_quantity=0,
            proposed_unit_price_paise=None,
            estimated_order_value_paise=None,
            rationale="; ".join(reasons),
            conditional_requirements="",
        )

    if req.budget_min_paise <= product.asking_price_paise <= req.budget_max_paise:
        price_score = 20
        proposed_unit = product.asking_price_paise
        reasons.append("Asking price fits directly within buyer budget range.")
    elif product.asking_price_paise < req.budget_min_paise:
        price_score = 20
        proposed_unit = product.asking_price_paise
        reasons.append("Asking price is below buyer minimum budget (flag budget-range confirmation).")
    else:
        # Buyer max budget overlaps permitted discount range [min_permitted, asking_price]
        price_score = 10
        proposed_unit = req.budget_max_paise
        reasons.append("Permitted negotiated price fits buyer maximum budget.")

    # Manufacturing & authentication requirement check
    mfg_pref = _normalize_text(req.manufacturing_preference)
    requires_verified_handwoven = req.authentication_required or ("verified handwoven" in mfg_pref)
    if requires_verified_handwoven and product.manufacturing_verification_status != "verified":
        conditions.append(
            f"Requires verified handwoven manufacturing proof; current product status is '{product.manufacturing_verification_status}'."
        )
        return MatchEvaluation(
            buyer_profile=buyer_profile,
            requirement=req,
            eligibility_status="CONDITIONAL_MATCH",
            compatibility_score=0,  # Conditional matches are never scored/ranked as eligible
            score_product=0,
            score_fabric=0,
            score_price=0,
            score_quantity=0,
            score_manufacturing=0,
            proposed_quantity=proposed_qty,
            proposed_unit_price_paise=proposed_unit,
            estimated_order_value_paise=proposed_unit * proposed_qty,
            rationale="; ".join(reasons + conditions),
            conditional_requirements="; ".join(conditions),
        )

    if mfg_pref in ("", "any", "machine-made accepted"):
        mfg_score = 5
    elif "handwoven" in mfg_pref and product.manufacturing_verification_status == "verified":
        mfg_score = 5
    else:
        mfg_score = 5

    prod_score = 40
    fab_score = 20
    total_score = prod_score + fab_score + price_score + qty_score + mfg_score
    status = "FULLY_ELIGIBLE" if is_full_lot else "PARTIAL_QUANTITY_MATCH"

    return MatchEvaluation(
        buyer_profile=buyer_profile,
        requirement=req,
        eligibility_status=status,
        compatibility_score=total_score,
        score_product=prod_score,
        score_fabric=fab_score,
        score_price=price_score,
        score_quantity=qty_score,
        score_manufacturing=mfg_score,
        proposed_quantity=proposed_qty,
        proposed_unit_price_paise=proposed_unit,
        estimated_order_value_paise=proposed_unit * proposed_qty,
        rationale="; ".join(reasons),
        conditional_requirements="",
    )


def generate_and_persist_matches(db: Session, product: Product) -> list[BuyerMatch]:
    """Run deterministic matching against all active buyer requirements and persist snapshots."""
    available_stock = product.inventory.available_stock if product.inventory else 0

    # Mark previous matches for this product stale before creating fresh snapshot
    db.query(BuyerMatch).filter(BuyerMatch.product_id == product.id, BuyerMatch.is_stale.is_(False)).update(
        {"is_stale": True}
    )

    reqs = (
        db.query(BuyerRequirement)
        .options(joinedload(BuyerRequirement.buyer_profile))
        .filter(BuyerRequirement.is_active.is_(True))
        .order_by(BuyerRequirement.id.asc())
        .all()
    )

    evaluations = [
        evaluate_buyer_against_product(
            product=product,
            available_stock=available_stock,
            buyer_profile=r.buyer_profile,
            req=r,
        )
        for r in reqs
    ]

    rank_order = {"FULLY_ELIGIBLE": 0, "PARTIAL_QUANTITY_MATCH": 1, "CONDITIONAL_MATCH": 2, "INELIGIBLE": 3}
    evaluations.sort(
        key=lambda ev: (
            rank_order.get(ev.eligibility_status, 9),
            -ev.compatibility_score,
            ev.buyer_profile.external_buyer_code or str(ev.buyer_profile.id),
        )
    )

    created: list[BuyerMatch] = []
    for ev in evaluations:
        row = BuyerMatch(
            product_id=product.id,
            buyer_profile_id=ev.buyer_profile.id,
            buyer_requirement_id=ev.requirement.id,
            eligibility_status=ev.eligibility_status,
            compatibility_score=ev.compatibility_score,
            score_product=ev.score_product,
            score_fabric=ev.score_fabric,
            score_price=ev.score_price,
            score_quantity=ev.score_quantity,
            score_manufacturing=ev.score_manufacturing,
            proposed_quantity=ev.proposed_quantity,
            suggested_unit_price_paise=ev.proposed_unit_price_paise,
            estimated_order_value_paise=ev.estimated_order_value_paise,
            rationale=ev.rationale,
            conditional_requirements=ev.conditional_requirements,
            product_snapshot_updated_at=product.updated_at,
            is_stale=False,
            is_simulated=ev.buyer_profile.is_simulated,
        )
        db.add(row)
        created.append(row)

    db.commit()
    for row in created:
        db.refresh(row)
    return created
