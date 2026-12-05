"""Deterministic KB-grounded & clearly-labelled simulated reference pricing for the 123 catalogue items."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogueEnrichment:
    reference_price_paise: int
    min_reference_price_paise: int
    max_reference_price_paise: int
    currency: str
    pricing_source: str
    pricing_status: str  # "REFERENCE_MARKET_RATE" | "SIMULATED_DEMO_PRICE"
    fabric_material: str
    textile_style: str
    description: str


# Exact items backed by WeaveID market-rate KB files (01_regional_saree_prices.txt,
# 02_everyday_clothing_prices.txt, 03_premium_and_festive_prices.txt, 04_handloom_price_references.txt).
# Values in INR (multiplied by 100 for integer paise storage).
_KB_MATCHES: list[tuple[tuple[str, ...], int, int, int, str]] = [
    (
        ("W007",),
        4990,
        3290,
        4990,
        "iTokri market reference guide — Bhagalpuri (4,990 INR) & Tussar silk (3,290 INR) starting guide (01_regional_saree_prices.txt)",
    ),
    (
        ("W025",),
        3990,
        3990,
        4990,
        "iTokri market reference guide — Chanderi silk starting price (01_regional_saree_prices.txt)",
    ),
    (
        ("W037",),
        3950,
        3400,
        4950,
        "iTokri market reference guide — Sambalpuri ikat starting price (01_regional_saree_prices.txt & 04_handloom_price_references.txt)",
    ),
    (
        ("W045",),
        2190,
        2190,
        11890,
        "iTokri Kanchipuram category starting price (material unspecified; not pure silk Kanjivaram benchmark) (01_regional_saree_prices.txt)",
    ),
    (
        ("W047",),
        6190,
        6190,
        8500,
        "iTokri market reference guide — Pochampally ikat starting price (01_regional_saree_prices.txt)",
    ),
    (
        ("W051",),
        11890,
        2650,
        25000,
        "iTokri handwoven Banarasi (2,650 INR) to Tilfi pure silk Banarasi (25,000 INR) guide (01_regional_saree_prices.txt & 03_premium_and_festive_prices.txt)",
    ),
    (
        ("W062", "W121"),
        18999,
        7999,
        51999,
        "Manyavar seller-stated sherwani category range 7,999–51,999 INR (03_premium_and_festive_prices.txt)",
    ),
    (
        ("W073",),
        5250,
        5250,
        6800,
        "iTokri market reference guide — Ilkal saree starting price (01_regional_saree_prices.txt)",
    ),
    (
        ("W074",),
        4900,
        4900,
        6200,
        "iTokri market reference guide — Maheshwari saree starting price (01_regional_saree_prices.txt)",
    ),
    (
        ("W076",),
        1750,
        1750,
        2990,
        "iTokri market reference guide — Kalamkari saree starting price (01_regional_saree_prices.txt)",
    ),
    (
        ("W078",),
        3400,
        3150,
        4490,
        "iTokri Bengal/handloom saree starting price (Begumpuri 3,150 / Handloom 3,400 INR) (04_handloom_price_references.txt)",
    ),
    (
        ("W079",),
        1990,
        1990,
        3650,
        "iTokri market reference guide — Bandhani saree starting price (01_regional_saree_prices.txt)",
    ),
    (
        ("W091",),
        2490,
        2490,
        3400,
        "iTokri category price guide — Plain saree starting price (02_everyday_clothing_prices.txt)",
    ),
    (
        ("W092",),
        1590,
        1590,
        2490,
        "iTokri category price guide — Hand block print saree starting price (02_everyday_clothing_prices.txt)",
    ),
    (
        ("W094",),
        2590,
        2590,
        3500,
        "iTokri category price guide — Chiffon saree starting price (02_everyday_clothing_prices.txt)",
    ),
    (
        ("W100", "W101", "W102", "W103"),
        1699,
        850,
        3293,
        "Fabindia cotton long kurta (850–1,699 INR) & Jaypore handloom kurta (3,293 INR) reference (02_everyday_clothing_prices.txt & 04_handloom_price_references.txt)",
    ),
    (
        ("W109", "W110", "W111", "W112", "W113"),
        1499,
        750,
        2499,
        "Fabindia men white cotton kurta sale/MRP reference (750–1,499 INR) (02_everyday_clothing_prices.txt)",
    ),
    (
        ("W118",),
        24999,
        6999,
        56999,
        "Mohey lehenga category advertised range 6,999–56,999 INR (03_premium_and_festive_prices.txt)",
    ),
    (
        ("W120",),
        25000,
        11890,
        25000,
        "iTokri Bomkai silk (11,890 INR) & Tilfi Banarasi bridal silk (25,000 INR) reference (01_regional_saree_prices.txt & 03_premium_and_festive_prices.txt)",
    ),
]


def _infer_material(name: str) -> str:
    low = name.lower()
    if "muga" in low:
        return "Muga silk (style reference)"
    if "tussar" in low:
        return "Tussar silk (style reference)"
    if "kosa" in low:
        return "Kosa silk (style reference)"
    if "pat silk" in low:
        return "Pat silk (style reference)"
    if "silk" in low or "kanjivaram" in low or "banarasi" in low or "paithani" in low or "patola" in low:
        return "Silk / silk-blend (style reference)"
    if "pashmina" in low or "woollen" in low or "wool" in low:
        return "Wool / Pashmina-style (reference)"
    if "linen" in low:
        return "Linen (style reference)"
    if "chiffon" in low:
        return "Chiffon (style reference)"
    if "georgette" in low:
        return "Georgette (style reference)"
    if "khadi" in low:
        return "Khadi-style weave (reference)"
    if "cotton" in low or "chikankari" in low or "kasavu" in low or "kota doria" in low:
        return "Cotton / cotton-blend (style reference)"
    return "Unspecified regional textile"


def _infer_style(name: str, collection: str, region: str) -> str:
    clean = name.strip()
    if region and region.lower() != "unspecified":
        return f"{clean} ({region} heritage style)"
    return f"{clean} ({collection.replace('_', ' ').title()})"


def enrich_catalogue_attributes(
    *,
    item_id: str,
    name: str,
    region: str,
    gender: str,
    collection: str,
    category: str,
) -> CatalogueEnrichment:
    """Return KB-matched reference prices or clearly labelled simulated demonstration prices."""
    material = _infer_material(name)
    style = _infer_style(name, collection, region)
    region_text = region if region and region.lower() != "unspecified" else "Pan-Indian collection"

    ref_inr: int | None = None
    min_inr: int | None = None
    max_inr: int | None = None
    source = ""
    status_label = "SIMULATED_DEMO_PRICE"

    for ids, r_inr, lo_inr, hi_inr, kb_src in _KB_MATCHES:
        if item_id in ids:
            ref_inr, min_inr, max_inr, source = r_inr, lo_inr, hi_inr, kb_src
            status_label = "REFERENCE_MARKET_RATE"
            break

    if ref_inr is None:
        # Per KB notes (e.g. Patola, Paithani, Mysore silk, Muga, Pat silk, shirts, daily sets):
        # no direct benchmark captured -> transparently tag SIMULATED_DEMO_PRICE.
        low = name.lower()
        cat = category.lower()
        if cat == "saree":
            if any(k in low for k in ("patola", "paithani", "mysore", "muga", "pat silk", "kosa", "uppada", "baluchari", "gadwal", "soft silk")):
                min_inr, ref_inr, max_inr = 4500, 7500, 12500
            elif "kasavu" in low or "kota" in low or "sungudi" in low or "kunbi" in low or "tribal" in low:
                min_inr, ref_inr, max_inr = 1850, 2950, 4400
            else:
                min_inr, ref_inr, max_inr = 1800, 2650, 3800
        elif cat == "lehenga":
            min_inr, ref_inr, max_inr = 4800, 7900, 14500
        elif cat == "anarkali":
            min_inr, ref_inr, max_inr = 3200, 5400, 8900
        elif cat == "traditional_regional_attire":
            if any(k in low for k in ("muga", "pashmina", "kullu", "jainsem", "goncha", "pheran")):
                min_inr, ref_inr, max_inr = 3800, 6200, 9800
            else:
                min_inr, ref_inr, max_inr = 2400, 3900, 6400
        elif cat == "ethnic_set":
            min_inr, ref_inr, max_inr = 2600, 4500, 8900
        elif cat in ("kurta", "kurti", "salwar_kameez"):
            if "silk" in low or "banarasi" in low or "festive" in low or "tussar" in low or "nehru" in low:
                min_inr, ref_inr, max_inr = 2800, 4600, 7500
            elif "dhoti" in low or "panche" in low or "pajama" in low or "punjab" in low or "sambalpuri" in low or "ikat" in low or "chikankari" in low:
                min_inr, ref_inr, max_inr = 1800, 2850, 4400
            else:
                min_inr, ref_inr, max_inr = 1100, 1750, 2800
        elif cat in ("shirt", "dhoti_mundu"):
            min_inr, ref_inr, max_inr = 950, 1450, 2350
        else:
            min_inr, ref_inr, max_inr = 1500, 2500, 4000

        source = (
            "Simulated demonstration price estimate (insufficient direct KB benchmark for this style/category; "
            "not a verified market quote)"
        )
        status_label = "SIMULATED_DEMO_PRICE"

    assert min_inr is not None and max_inr is not None
    description = (
        f"Curated {name} style showcase representing {region_text} ({gender}'s {category.replace('_', ' ')}). "
        f"Displayed as an illustrative catalogue style reference; use Purchasable Artisan Listings or Buyer Requirements "
        f"to connect directly with weavers for physical custom or ready-stock orders."
    )
    return CatalogueEnrichment(
        reference_price_paise=ref_inr * 100,
        min_reference_price_paise=min_inr * 100,
        max_reference_price_paise=max_inr * 100,
        currency="INR",
        pricing_source=source,
        pricing_status=status_label,
        fabric_material=material,
        textile_style=style,
        description=description,
    )
