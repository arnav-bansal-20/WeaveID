"""Import the 30 simulated buyer profiles from knowledge_base/WeaveID_Buyer_Directory."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.models.marketplace import BuyerRequirement
from app.models.user import BuyerProfile

BUYER_DIR_FILES = (
    "01_saree_buyers.txt",
    "02_everyday_clothing_buyers.txt",
    "03_handloom_and_festive_buyers.txt",
    "04_bulk_and_individual_buyers.txt",
)


def _parse_int_range(raw: str) -> tuple[int, int]:
    cleaned = raw.strip().replace(",", "")
    if "-" in cleaned:
        left, right = cleaned.split("-", 1)
        return int(left.strip()), int(right.strip())
    val = int(cleaned)
    return val, val


def parse_simulated_buyer_line(line: str, source_file: str) -> dict[str, object] | None:
    stripped = line.strip()
    if not stripped.startswith("Buyer ID:"):
        return None

    fields: dict[str, str] = {}
    for segment in stripped.split("|"):
        if ":" not in segment:
            continue
        k, v = segment.split(":", 1)
        fields[k.strip().lower()] = v.strip()

    buyer_code = fields["buyer id"]
    city = fields.get("city", "")
    buyer_type = fields.get("buyer type", "individual")
    requested_product = fields.get("requested product", "")
    fabric = fields.get("fabric", "any")
    budget_min_inr, budget_max_inr = _parse_int_range(fields["budget per unit inr"])
    qty_min, qty_max = _parse_int_range(fields["quantity"])
    mfg_pref = fields.get("manufacturing preference", "any")

    return {
        "external_buyer_code": buyer_code,
        "city": city,
        "buyer_type": buyer_type,
        "requested_product": requested_product,
        "fabric_preference": fabric,
        "budget_min_paise": budget_min_inr * 100,
        "budget_max_paise": budget_max_inr * 100,
        "quantity_min": qty_min,
        "quantity_max": qty_max,
        "manufacturing_preference": mfg_pref,
        "source_reference": source_file,
    }


def import_simulated_buyers(db: Session, buyer_dir: Path) -> int:
    if not buyer_dir.exists():
        raise FileNotFoundError(f"Buyer directory not found: {buyer_dir}")

    imported = 0
    for fname in BUYER_DIR_FILES:
        fpath = buyer_dir / fname
        if not fpath.exists():
            continue
        for line in fpath.read_text(encoding="utf-8").splitlines():
            parsed = parse_simulated_buyer_line(line, fname)
            if parsed is None:
                continue

            code = str(parsed["external_buyer_code"])
            profile = (
                db.query(BuyerProfile)
                .filter(BuyerProfile.external_buyer_code == code)
                .first()
            )
            if profile is None:
                profile = BuyerProfile(
                    user_id=None,
                    external_buyer_code=code,
                    business_or_buyer_name=f"Simulated {str(parsed['buyer_type']).title()} ({code})",
                    buyer_type=str(parsed["buyer_type"]),
                    city=str(parsed["city"]),
                    state="",
                    is_simulated=True,
                    contact_email=None,
                    contact_phone=None,
                    status="simulated",
                )
                db.add(profile)
                db.flush()

                mfg_pref = str(parsed["manufacturing_preference"])
                db.add(
                    BuyerRequirement(
                        buyer_profile_id=profile.id,
                        product_category=str(parsed["requested_product"]),
                        textile_style=str(parsed["requested_product"]),
                        fabric_preference=str(parsed["fabric_preference"]),
                        budget_min_paise=int(parsed["budget_min_paise"]),
                        budget_max_paise=int(parsed["budget_max_paise"]),
                        quantity_min=int(parsed["quantity_min"]),
                        quantity_max=int(parsed["quantity_max"]),
                        manufacturing_preference=mfg_pref,
                        authentication_required="verified" in mfg_pref.lower(),
                        is_active=True,
                        is_simulated=True,
                        source_reference=str(parsed["source_reference"]),
                    )
                )
            imported += 1

    db.commit()
    return imported
