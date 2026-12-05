"""Idempotent WeaveID Phase 8 demonstration seed and safe demo-only reset script.

Creates clearly labelled demonstration accounts and records:
  - Demo Seller : demo.seller@weaveid.in / DemoSeller!2026
  - Demo Buyer  : demo.buyer@weaveid.in  / DemoBuyer!2026
  - Demo Admin  : demo.admin@weaveid.in  / DemoAdmin!2026 (restricted for dispute demo)

Main Sambalpuri Ikat Scenario (verified through live backend business/pricing engines):
  - Quantity                     : 10 sarees
  - Production cost              : INR 2,200 / saree (220,000 paise)
  - Asking price                 : INR 3,500 / saree (350,000 paise)
  - Minimum acceptable price     : INR 3,000 / saree (300,000 paise)
  - Maximum discount             : 10%
  - Minimum permitted price      : INR 3,150 / saree (315,000 paise)
  - Commission                   : 5% (INR 1,750 / 175,000 paise)
  - Gross order value            : INR 35,000 (3,500,000 paise)
  - Artisan entitlement          : INR 33,250 (3,325,000 paise)
  - Estimated artisan profit     : INR 11,250 (1,125,000 paise)

Usage:
  .\\.venv\\Scripts\\python.exe -m backend.scripts.seed_demo
  .\\.venv\\Scripts\\python.exe -m backend.scripts.seed_demo --reset-demo
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
os.chdir(str(ROOT))

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.marketplace import BuyerMatch, BuyerRequirement, Negotiation, Order, Product  # noqa: E402
from app.models.user import ArtisanProfile, BuyerProfile, Role, User  # noqa: E402
from app.security.password import hash_password  # noqa: E402

DEMO_SELLER_EMAIL = "demo.seller@weaveid.in"
DEMO_SELLER_PASS = "DemoSeller!2026"
DEMO_BUYER_EMAIL = "demo.buyer@weaveid.in"
DEMO_BUYER_PASS = "DemoBuyer!2026"
DEMO_ADMIN_EMAIL = "demo.admin@weaveid.in"
DEMO_ADMIN_PASS = "DemoAdmin!2026"


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _ensure_restricted_demo_admin() -> None:
    """Create optional restricted admin account for dispute demonstrations only."""
    with SessionLocal() as db:
        if db.query(User).filter(User.email == DEMO_ADMIN_EMAIL).first() is not None:
            return
        admin_role = db.query(Role).filter(Role.name == "admin").first()
        if admin_role is None:
            admin_role = Role(name="admin", description="Restricted platform administrator role")
            db.add(admin_role)
            db.flush()
        db.add(
            User(
                email=DEMO_ADMIN_EMAIL,
                full_name="Dispute Arbiter (Demo Admin)",
                password_hash=hash_password(DEMO_ADMIN_PASS),
                role_id=admin_role.id,
                is_active=True,
            )
        )
        db.commit()


def reset_demo_records_only() -> list[str]:
    """Safely archive/isolate ONLY demonstration accounts without touching real users or ledger triggers."""
    ts = int(time.time())
    archived: list[str] = []
    with SessionLocal() as db:
        for email in (DEMO_SELLER_EMAIL, DEMO_BUYER_EMAIL, DEMO_ADMIN_EMAIL):
            u = db.query(User).filter(User.email == email).first()
            if u is None:
                continue
            art = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == u.id).first()
            if art is not None:
                # Hide archived demo products from buyer browsing without breaking historical FK ledgers
                for p in db.query(Product).filter(Product.artisan_id == art.id).all():
                    p.is_deleted = True
                    p.listing_status = "archived"
                art.display_name = f"{art.display_name} [Archived {ts}]"
            bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == u.id).first()
            if bp is not None:
                for req in db.query(BuyerRequirement).filter(BuyerRequirement.buyer_profile_id == bp.id).all():
                    db.query(BuyerMatch).filter(BuyerMatch.buyer_requirement_id == req.id).delete()
                    db.delete(req)
                bp.business_or_buyer_name = f"{bp.business_or_buyer_name} [Archived {ts}]"
                bp.contact_email = f"archived+{ts}.{email}"
            u.is_active = False
            u.email = f"archived+{ts}.{email}"
            archived.append(email)
        db.commit()
    return archived


def _login_or_register(
    client: TestClient,
    *,
    email: str,
    password: str,
    full_name: str,
    role: str,
    state: str,
    village_or_town: str = "",
    city: str = "",
    buyer_type: str = "boutique",
) -> dict:
    login_resp = client.post("/api/auth/login", json={"email": email, "password": password})
    if login_resp.status_code == 200:
        return login_resp.json()

    reg_resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "role": role,
            "state": state,
            "village_or_town": village_or_town,
            "city": city,
            "buyer_type": buyer_type,
            "preferred_language": "hi" if role == "artisan" else "en",
        },
    )
    if reg_resp.status_code == 201:
        return reg_resp.json()
    raise RuntimeError(f"Failed login/register for {email}: {reg_resp.status_code} {reg_resp.text}")


def _find_sample_dataset_images() -> list[Path]:
    candidates: list[Path] = []
    for ds_dir in (
        ROOT / "datasets" / "HandloomGCN" / "Our_Handloom_Dataset",
        ROOT / "datasets" / "Neural-Loom" / "saree body",
    ):
        if not ds_dir.exists():
            continue
        for p in sorted(ds_dir.rglob("*.jpg")):
            if 30_000 < p.stat().st_size < 2_000_000:
                candidates.append(p)
                if len(candidates) >= 3:
                    return candidates
    return candidates


def seed_demo_data(*, reset: bool = False) -> dict[str, object]:
    archived: list[str] = []
    if reset:
        archived = reset_demo_records_only()

    _ensure_restricted_demo_admin()
    client = TestClient(app)

    seller = _login_or_register(
        client,
        email=DEMO_SELLER_EMAIL,
        password=DEMO_SELLER_PASS,
        full_name="Ramesh Meher (Demo Weaver)",
        role="artisan",
        state="Odisha",
        village_or_town="Bargarh, Sambalpur",
    )
    buyer = _login_or_register(
        client,
        email=DEMO_BUYER_EMAIL,
        password=DEMO_BUYER_PASS,
        full_name="Ananya Crafts Boutique (Demo Buyer)",
        role="buyer",
        state="Karnataka",
        city="Bengaluru",
        buyer_type="boutique",
    )

    s_hdr = _auth_headers(seller["access_token"])
    b_hdr = _auth_headers(buyer["access_token"])

    client.patch(
        "/api/artisans/me",
        headers=s_hdr,
        json={"textile_specialization": "Sambalpuri Ikat & Silk Sarees", "years_experience": 18},
    )

    # Verify exact Phase 8 main scenario numbers via live pricing engine
    pricing_check = client.post(
        "/api/pricing/calculate",
        headers=s_hdr,
        json={
            "unit_price_paise": 350000,
            "quantity": 10,
            "production_cost_paise": 220000,
            "asking_price_paise": 350000,
            "minimum_acceptable_price_paise": 300000,
            "max_discount_pct": "10.00",
        },
    ).json()
    assert pricing_check["minimum_permitted_unit_price_paise"] == 315000, pricing_check
    assert pricing_check["gross_sales_paise"] == 3500000, pricing_check
    assert pricing_check["platform_commission_paise"] == 175000, pricing_check
    assert pricing_check["estimated_artisan_net_receipt_paise"] == 3325000, pricing_check
    assert pricing_check["estimated_artisan_profit_paise"] == 1125000, pricing_check

    sample_imgs = _find_sample_dataset_images()
    existing_prods = client.get("/api/products?mine=true", headers=s_hdr).json()
    by_name = {p["name"]: p for p in existing_prods}

    demo_specs = [
        {
            "name": "[Demo Sample] Sambalpuri Ikat Cotton Saree",
            "clothing_category": "Saree",
            "fabric_material": "Pure Cotton",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "colour": "Maroon & Temple Ivory",
            "description": (
                "Main demonstration sample using preserved dataset photography. "
                "Price INR 3,500/unit, min floor INR 3,000, max discount 10% (min permitted INR 3,150)."
            ),
            "manufacturing_claim": "unverified",
            "production_cost_paise": 220000,
            "asking_price_paise": 350000,
            "minimum_acceptable_price_paise": 300000,
            "max_discount_pct": "10.00",
            "available_stock": 20,
            "production_time_days": 14,
            "img": sample_imgs[0] if len(sample_imgs) > 0 else None,
        },
        {
            "name": "[Demo Sample] Kanjeevaram Zari Silk Saree",
            "clothing_category": "Saree",
            "fabric_material": "Mulberry Silk",
            "textile_style": "Kanjeevaram",
            "region": "Tamil Nadu",
            "colour": "Crimson & Antique Gold",
            "description": (
                "Second demonstration sample for buyer browsing, negotiation, and pending approval cards. "
                "Manufacturing claim remains unverified without physical audit."
            ),
            "manufacturing_claim": "unverified",
            "production_cost_paise": 520000,
            "asking_price_paise": 850000,
            "minimum_acceptable_price_paise": 750000,
            "max_discount_pct": "10.00",
            "available_stock": 8,
            "production_time_days": 18,
            "img": sample_imgs[1] if len(sample_imgs) > 1 else (sample_imgs[0] if sample_imgs else None),
        },
    ]

    created_products: list[dict] = []
    for spec in demo_specs:
        if spec["name"] in by_name:
            created_products.append(by_name[spec["name"]])
            continue
        payload = {k: v for k, v in spec.items() if k != "img"}
        prod = client.post("/api/products", headers=s_hdr, json=payload).json()
        if spec["img"] is not None:
            with spec["img"].open("rb") as fh:
                client.post(
                    f"/api/products/{prod['id']}/images",
                    headers=s_hdr,
                    files={"file": (spec["img"].name, fh, "image/jpeg")},
                )
        app_card = client.post(
            "/api/chat/voice-proposal",
            headers=s_hdr,
            json={
                "proposed_action": "publish_listing",
                "product_id": prod["id"],
                "quantity": prod["available_stock"],
                "unit_price_paise": prod["asking_price_paise"],
                "spoken_transcript": f"Demo seed publish {prod['name']}",
            },
        ).json()
        client.post(
            f"/api/approvals/{app_card['approval_id']}/approve",
            headers=s_hdr,
            json={"reason": "Demo setup listing approval", "idempotency_key": f"demo-pub-{prod['id']}"},
        )
        created_products.append(client.get(f"/api/products/{prod['id']}", headers=s_hdr).json())

    p1, p2 = created_products[0], created_products[1]

    # Sample Buyer Requirement & Buyer Compatibility Matches
    reqs = client.get("/api/buyers/requirements", headers=b_hdr).json()
    if not reqs:
        client.post(
            "/api/buyers/requirements",
            headers=b_hdr,
            json={
                "product_category": "Saree",
                "textile_style": "Sambalpuri Ikat",
                "fabric_preference": "Pure Cotton",
                "budget_min_paise": 300000,
                "budget_max_paise": 420000,
                "quantity_min": 5,
                "quantity_max": 15,
                "manufacturing_preference": "any",
            },
        )
    matches = client.post(f"/api/products/{p1['id']}/matches", headers=s_hdr).json()

    # Reference Fabric Swatch ONLY (no fabricated VerificationRecord MATCH!)
    fps = client.get("/api/fingerprints", headers=s_hdr).json()
    demo_fp = next((f for f in fps if f["product_id"] == p1["id"]), None)
    if demo_fp is None and sample_imgs:
        with sample_imgs[0].open("rb") as fh:
            fp_resp = client.post(
                "/api/fingerprints/register",
                headers=s_hdr,
                data={
                    "product_id": str(p1["id"]),
                    "piece_code": f"DEMO-SAMB-{p1['id']}",
                    "region_label": "pallu_border",
                    "notes": "Demo reference swatch (no fabricated verification outcomes).",
                },
                files={"file": (sample_imgs[0].name, fh, "image/jpeg")},
            )
            if fp_resp.status_code == 201:
                demo_fp = fp_resp.json()

    # Main Demonstration Scenario Order: 10 sarees x INR 3,500 = INR 35,000 -> Funded Simulated Escrow
    orders = client.get("/api/orders", headers=b_hdr).json()
    demo_order = next((o for o in orders if o["product_id"] == p1["id"] and o["quantity"] == 10), None)
    if demo_order is None:
        neg1 = client.post(
            "/api/negotiations",
            headers=b_hdr,
            json={"product_id": p1["id"], "requested_quantity": 10, "initial_offer_paise": 340000},
        ).json()
        client.post(
            f"/api/negotiations/{neg1['id']}/counteroffer",
            headers=s_hdr,
            json={"offered_quantity": 10, "unit_price_paise": 350000, "note": "Agreed demo rate INR 3,500/saree"},
        )
        acc_card = client.post(
            f"/api/negotiations/{neg1['id']}/request-acceptance",
            headers=s_hdr,
            json={"note": "Accept 10 sarees x INR 3,500 terms"},
        ).json()
        client.post(
            f"/api/approvals/{acc_card['approval_id']}/approve",
            headers=s_hdr,
            json={"reason": "Demo terms approved", "idempotency_key": f"demo-neg-acc-{neg1['id']}"},
        )
        demo_order = client.post(
            "/api/orders",
            headers=b_hdr,
            json={
                "product_id": p1["id"],
                "negotiation_id": neg1["id"],
                "quantity": 10,
                "unit_price_paise": 350000,
            },
        ).json()
        conf_card = client.post(f"/api/orders/{demo_order['id']}/request-confirmation", headers=s_hdr).json()
        client.post(
            f"/api/approvals/{conf_card['approval_id']}/approve",
            headers=s_hdr,
            json={"reason": "Demo order confirmed", "idempotency_key": f"demo-ord-conf-{demo_order['id']}"},
        )
        esc = client.post(f"/api/orders/{demo_order['id']}/escrow", headers=b_hdr, json={}).json()
        client.post(
            f"/api/escrow/{esc['id']}/fund",
            headers=b_hdr,
            json={
                "expected_amount_paise": 3500000,
                "buyer_confirmed": True,
                "idempotency_key": f"demo-fund-{esc['id']}",
            },
        )
        demo_order = client.get(f"/api/orders/{demo_order['id']}", headers=b_hdr).json()

    # Open Negotiation & Pending Approval Card on Product 2
    negs = client.get("/api/negotiations", headers=b_hdr).json()
    if not any(n["product_id"] == p2["id"] and n["status"] == "open" for n in negs):
        neg2 = client.post(
            "/api/negotiations",
            headers=b_hdr,
            json={"product_id": p2["id"], "requested_quantity": 3, "initial_offer_paise": 800000},
        ).json()
        client.post(
            f"/api/negotiations/{neg2['id']}/request-acceptance",
            headers=s_hdr,
            json={"note": "Pending approval card for 3 Kanjeevaram sarees @ INR 8,000"},
        )

    return {
        "reset_archived_accounts": archived,
        "seller_email": DEMO_SELLER_EMAIL,
        "buyer_email": DEMO_BUYER_EMAIL,
        "admin_email": DEMO_ADMIN_EMAIL,
        "product_ids": [p1["id"], p2["id"]],
        "matches_count": len(matches),
        "pricing_verified": {
            "minimum_permitted_unit_price_paise": pricing_check["minimum_permitted_unit_price_paise"],
            "gross_sales_paise": pricing_check["gross_sales_paise"],
            "platform_commission_paise": pricing_check["platform_commission_paise"],
            "estimated_artisan_net_receipt_paise": pricing_check["estimated_artisan_net_receipt_paise"],
            "estimated_artisan_profit_paise": pricing_check["estimated_artisan_profit_paise"],
        },
        "demo_order_code": demo_order["order_code"],
        "demo_escrow_id": demo_order.get("escrow_id"),
        "demo_fingerprint_id": demo_fp["fingerprint_id"] if demo_fp else None,
    }


if __name__ == "__main__":
    do_reset = "--reset-demo" in sys.argv
    summary = seed_demo_data(reset=do_reset)
    print("WeaveID Phase 8 demonstration data ready:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
