"""Automated tests for WeaveID Phase 4: Buyers, Matching, Pricing, Negotiations, Approvals, Outreach, Orders & AI."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from app.models.ai_approval import ApprovalRequest
from app.models.marketplace import Order, Product, ProductInventory


def _reg(client, email: str, role: str = "artisan", full_name: str = "Test User") -> dict:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": full_name,
            "role": role,
            "state": "Odisha",
            "city": "Bhubaneswar",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def _create_sambalpuri_product(client, token: str, stock: int = 10) -> dict:
    res = client.post(
        "/api/products",
        headers=_hdr(token),
        json={
            "name": "Sambalpuri Ikat cotton saree",
            "clothing_category": "Saree",
            "fabric_material": "Cotton",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "description": "Traditional Sambalpuri Ikat weave.",
            "manufacturing_claim": "handwoven",
            "production_cost_paise": 220000,
            "asking_price_paise": 350000,
            "minimum_acceptable_price_paise": 300000,
            "max_discount_pct": "10.00",
            "available_stock": stock,
            "production_time_days": 10,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_real_buyer_registration_and_requirements_crud(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    b1 = _reg(client, "real_buyer1@example.com", role="buyer", full_name="Priya Boutique")
    b2 = _reg(client, "real_buyer2@example.com", role="buyer", full_name="Other Buyer")

    me = client.get("/api/buyers/me", headers=_hdr(b1["access_token"]))
    assert me.status_code == 200
    assert me.json()["is_simulated"] is False

    upd = client.patch(
        "/api/buyers/me",
        headers=_hdr(b1["access_token"]),
        json={"city": "Jaipur", "contact_phone": "+91-9800000001"},
    )
    assert upd.status_code == 200
    assert upd.json()["city"] == "Jaipur"

    req = client.post(
        "/api/buyers/requirements",
        headers=_hdr(b1["access_token"]),
        json={
            "product_category": "Sambalpuri Ikat saree",
            "textile_style": "Sambalpuri Ikat",
            "fabric_preference": "cotton",
            "budget_min_paise": 300000,
            "budget_max_paise": 400000,
            "quantity_min": 2,
            "quantity_max": 6,
            "manufacturing_preference": "any",
        },
    )
    assert req.status_code == 201
    req_id = req.json()["id"]

    # Another buyer cannot edit or delete b1's requirement
    assert (
        client.patch(
            f"/api/buyers/requirements/{req_id}",
            headers=_hdr(b2["access_token"]),
            json={"quantity_max": 12},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/buyers/requirements/{req_id}", headers=_hdr(b2["access_token"])).status_code == 403

    assert len(client.get("/api/buyers/requirements", headers=_hdr(b1["access_token"])).json()) == 1
    assert client.delete(f"/api/buyers/requirements/{req_id}", headers=_hdr(b1["access_token"])).status_code == 200

    # Simulated buyers never disclose private contact details in artisan list
    art = _reg(client, "art_list_buyers@example.com", role="artisan")
    sim_list = client.get("/api/buyers/simulated", headers=_hdr(art["access_token"])).json()
    assert len(sim_list) == 30
    assert "contact_email" not in sim_list[0]
    assert "contact_phone" not in sim_list[0]


def test_sambalpuri_ikat_matching_and_stale_revalidation(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    art = _reg(client, "odisha_weaver@example.com", role="artisan")
    prod = _create_sambalpuri_product(client, art["access_token"], stock=10)
    assert prod["minimum_permitted_price_paise"] == 315000  # ₹3,150

    res = client.post(f"/api/products/{prod['id']}/matches", headers=_hdr(art["access_token"]))
    assert res.status_code == 201, res.text
    by_code = {m["buyer_code"]: m for m in res.json() if m["buyer_code"]}

    # WB004: qty 5-15, budget 3200-4500, any -> FULLY_ELIGIBLE (100)
    assert by_code["WB004"]["eligibility_status"] == "FULLY_ELIGIBLE"
    assert by_code["WB004"]["compatibility_score"] == 100
    assert by_code["WB004"]["proposed_quantity"] == 10
    assert by_code["WB004"]["proposed_unit_price_paise"] == 350000

    # WB027: qty 1-2, budget 3000-4000, any -> PARTIAL_QUANTITY_MATCH (90)
    assert by_code["WB027"]["eligibility_status"] == "PARTIAL_QUANTITY_MATCH"
    assert by_code["WB027"]["compatibility_score"] == 90
    assert by_code["WB027"]["proposed_quantity"] == 2
    assert by_code["WB027"]["proposed_unit_price_paise"] == 350000

    # WB023: verified handwoven required, product unverified -> CONDITIONAL_MATCH (0)
    assert by_code["WB023"]["eligibility_status"] == "CONDITIONAL_MATCH"
    assert by_code["WB023"]["compatibility_score"] == 0
    assert "verified handwoven" in by_code["WB023"]["conditional_requirements"].lower()

    # WB025: min qty 20 > stock 10 -> INELIGIBLE (0)
    assert by_code["WB025"]["eligibility_status"] == "INELIGIBLE"
    assert by_code["WB025"]["compatibility_score"] == 0

    # Stale match check: updating product makes match stale & blocks opening negotiation from stale match
    client.patch(
        f"/api/products/{prod['id']}",
        headers=_hdr(art["access_token"]),
        json={"description": "Updated description"},
    )
    stale_neg = client.post(
        "/api/negotiations",
        headers=_hdr(art["access_token"]),
        json={
            "product_id": prod["id"],
            "buyer_profile_id": by_code["WB004"]["buyer_profile_id"],
            "match_id": by_code["WB004"]["match_id"],
            "requested_quantity": 10,
        },
    )
    assert stale_neg.status_code == 409


def test_pricing_calculations_and_offer_validation(test_db_and_client):
    client, Session, _settings = test_db_and_client
    art = _reg(client, "pricing_art@example.com", role="artisan")
    buyer = _reg(client, "pricing_buyer@example.com", role="buyer")
    prod = _create_sambalpuri_product(client, art["access_token"], stock=10)

    # Publish product so buyer can query public pricing endpoints
    with Session() as db:
        p = db.get(Product, prod["id"])
        p.listing_status = "published"
        db.commit()

    # Financial test: 10 sarees at ₹3,500 each, 5% commission
    calc = client.post(
        "/api/pricing/calculate",
        headers=_hdr(art["access_token"]),
        json={"product_id": prod["id"], "unit_price_paise": 350000, "quantity": 10, "commission_rate_bps": 500},
    )
    assert calc.status_code == 200
    cj = calc.json()
    assert cj["gross_sales_paise"] == 3500000  # ₹35,000
    assert cj["platform_commission_paise"] == 175000  # ₹1,750
    assert cj["estimated_artisan_net_receipt_paise"] == 3325000  # ₹33,250
    assert cj["total_production_cost_paise"] == 2200000  # ₹22,000
    assert cj["estimated_artisan_profit_paise"] == 1125000  # ₹11,250
    assert cj["minimum_permitted_unit_price_paise"] == 315000  # ₹3,150

    # Buyer view MUST NOT expose private cost, profit, or minimum permitted price
    bcalc = client.post(
        "/api/pricing/calculate",
        headers=_hdr(buyer["access_token"]),
        json={"product_id": prod["id"], "unit_price_paise": 350000, "quantity": 10},
    )
    assert bcalc.status_code == 200
    bj = bcalc.json()
    assert "total_production_cost_paise" not in bj
    assert "estimated_artisan_profit_paise" not in bj
    assert "minimum_permitted_unit_price_paise" not in bj

    # Offer validation test cases: 2900, 3000, 3149 invalid; 3150, 3300, 3500 valid
    for inr, expected_ok in [(2900, False), (3000, False), (3149, False), (3150, True), (3300, True), (3500, True)]:
        vr = client.post(
            "/api/pricing/validate-offer",
            headers=_hdr(buyer["access_token"]),
            json={"product_id": prod["id"], "offered_unit_price_paise": inr * 100, "quantity": 10},
        )
        assert vr.status_code == 200
        assert vr.json()["is_acceptable"] is expected_ok
        assert "minimum_permitted_unit_price_paise" not in vr.json()


def test_negotiation_offer_history_and_floor_enforcement(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    art = _reg(client, "neg_art@example.com", role="artisan")
    prod = _create_sambalpuri_product(client, art["access_token"], stock=10)
    matches = client.post(f"/api/products/{prod['id']}/matches", headers=_hdr(art["access_token"])).json()
    wb004 = next(m for m in matches if m["buyer_code"] == "WB004")

    neg = client.post(
        "/api/negotiations",
        headers=_hdr(art["access_token"]),
        json={
            "product_id": prod["id"],
            "buyer_profile_id": wb004["buyer_profile_id"],
            "match_id": wb004["match_id"],
            "requested_quantity": 10,
        },
    ).json()
    neg_id = neg["id"]

    # Out-of-bounds offers recorded as REJECTED_OUT_OF_BOUNDS, never accepted
    for bad_inr in (2900, 3000, 3149):
        o = client.post(
            f"/api/negotiations/{neg_id}/offers",
            headers=_hdr(art["access_token"]),
            json={"offered_quantity": 10, "unit_price_paise": bad_inr * 100},
        )
        assert o.status_code == 201
        assert o.json()["offer_status"] == "REJECTED_OUT_OF_BOUNDS"

    # Valid offer at ₹3,150
    o_ok = client.post(
        f"/api/negotiations/{neg_id}/offers",
        headers=_hdr(art["access_token"]),
        json={"offered_quantity": 10, "unit_price_paise": 315000},
    )
    assert o_ok.status_code == 201
    assert o_ok.json()["offer_status"] == "PENDING"

    # Immutable history has initial asking + 3 rejected + 1 valid = 5 rows
    hist = client.get(f"/api/negotiations/{neg_id}/history", headers=_hdr(art["access_token"])).json()
    assert len(hist) == 5

    # Request acceptance -> creates PENDING_APPROVAL card -> approve -> negotiation accepted
    app_card = client.post(
        f"/api/negotiations/{neg_id}/request-acceptance",
        headers=_hdr(art["access_token"]),
        json={"note": "Accept 3150 offer"},
    )
    assert app_card.status_code == 201
    app_id = app_card.json()["approval_id"]
    approved = client.post(
        f"/api/approvals/{app_id}/approve",
        headers=_hdr(art["access_token"]),
        json={"reason": "Approved ₹3,150"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "EXECUTED"


def test_human_approval_security_expiry_replay_tamper_and_order_inventory(test_db_and_client):
    client, Session, _settings = test_db_and_client
    art = _reg(client, "ord_art@example.com", role="artisan")
    other = _reg(client, "ord_other@example.com", role="artisan")
    prod = _create_sambalpuri_product(client, art["access_token"], stock=10)
    buyers = client.get("/api/buyers/simulated", headers=_hdr(art["access_token"])).json()
    wb004 = next(b for b in buyers if b["external_buyer_code"] == "WB004")

    # 1. Order created in DRAFT without simulated acceptance cannot request confirmation
    ord1 = client.post(
        "/api/orders",
        headers=_hdr(art["access_token"]),
        json={
            "product_id": prod["id"],
            "buyer_profile_id": wb004["id"],
            "quantity": 6,
            "unit_price_paise": 350000,
            "simulated_buyer_accepted": False,
        },
    ).json()
    assert ord1["status"] == "DRAFT"
    assert ord1["is_simulated"] is True
    assert client.post(f"/api/orders/{ord1['id']}/request-confirmation", headers=_hdr(art["access_token"])).status_code == 409

    # Accept simulated buyer terms & request confirmation
    client.post(f"/api/orders/{ord1['id']}/accept-simulated", headers=_hdr(art["access_token"]), json={"note": "Sim buyer ok"})
    app_card = client.post(f"/api/orders/{ord1['id']}/request-confirmation", headers=_hdr(art["access_token"])).json()
    app_id = app_card["approval_id"]

    # Another user cannot approve
    assert client.post(f"/api/approvals/{app_id}/approve", headers=_hdr(other["access_token"]), json={}).status_code == 403

    # Expired approval cannot execute
    with Session() as db:
        req = db.get(ApprovalRequest, app_id)
        req.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert client.post(f"/api/approvals/{app_id}/approve", headers=_hdr(art["access_token"]), json={}).status_code == 410
    assert client.get(f"/api/approvals/{app_id}", headers=_hdr(art["access_token"])).json()["status"] == "EXPIRED"

    # Tampered/modified order terms invalidate approval
    with Session() as db:
        ord_row = db.get(Order, ord1["id"])
        ord_row.status = "DRAFT"
        db.commit()
    app_card2 = client.post(f"/api/orders/{ord1['id']}/request-confirmation", headers=_hdr(art["access_token"])).json()
    app_id2 = app_card2["approval_id"]
    with Session() as db:
        ord_row = db.get(Order, ord1["id"])
        ord_row.total_amount_paise = 999999
        db.commit()
    assert client.post(f"/api/approvals/{app_id2}/approve", headers=_hdr(art["access_token"]), json={}).status_code == 409

    # Restore valid order, create fresh approval, approve with idempotency key -> reserves 6 of 10 units
    with Session() as db:
        ord_row = db.get(Order, ord1["id"])
        ord_row.total_amount_paise = 6 * 350000
        ord_row.status = "DRAFT"
        db.commit()
    app_card3 = client.post(f"/api/orders/{ord1['id']}/request-confirmation", headers=_hdr(art["access_token"])).json()
    app_id3 = app_card3["approval_id"]

    ok_exec = client.post(
        f"/api/approvals/{app_id3}/approve",
        headers=_hdr(art["access_token"]),
        json={"reason": "Confirm 6 units", "idempotency_key": "idem-ord1-confirm"},
    )
    assert ok_exec.status_code == 200
    assert ok_exec.json()["status"] == "EXECUTED"

    # Replay with different key rejected; same key returns EXECUTED without double reservation
    assert client.post(f"/api/approvals/{app_id3}/approve", headers=_hdr(art["access_token"]), json={}).status_code == 409
    replay_idem = client.post(
        f"/api/approvals/{app_id3}/approve",
        headers=_hdr(art["access_token"]),
        json={"idempotency_key": "idem-ord1-confirm"},
    )
    assert replay_idem.status_code == 200

    prod_after = client.get(f"/api/products/{prod['id']}", headers=_hdr(art["access_token"])).json()
    assert prod_after["available_stock"] == 4
    assert prod_after["reserved_stock"] == 6

    # Cancel order -> releases reserved stock back to 10
    canc = client.post(
        f"/api/orders/{ord1['id']}/cancel",
        headers=_hdr(art["access_token"]),
        json={"reason": "Buyer cancelled"},
    )
    assert canc.status_code == 200
    assert canc.json()["status"] == "CANCELLED"
    prod_restored = client.get(f"/api/products/{prod['id']}", headers=_hdr(art["access_token"])).json()
    assert prod_restored["available_stock"] == 10
    assert prod_restored["reserved_stock"] == 0


def test_concurrent_order_confirmations_prevent_overselling(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    art = _reg(client, "conc_art@example.com", role="artisan")
    prod = _create_sambalpuri_product(client, art["access_token"], stock=10)
    buyers = client.get("/api/buyers/simulated", headers=_hdr(art["access_token"])).json()
    wb004 = next(b for b in buyers if b["external_buyer_code"] == "WB004")

    # Create two pending orders each requesting 6 units (total 12 > 10 stock)
    app_ids = []
    for _ in range(2):
        o = client.post(
            "/api/orders",
            headers=_hdr(art["access_token"]),
            json={
                "product_id": prod["id"],
                "buyer_profile_id": wb004["id"],
                "quantity": 6,
                "unit_price_paise": 350000,
                "simulated_buyer_accepted": True,
            },
        ).json()
        app_ids.append(
            client.post(f"/api/orders/{o['id']}/request-confirmation", headers=_hdr(art["access_token"])).json()["approval_id"]
        )

    def _approve(aid: int) -> int:
        return client.post(f"/api/approvals/{aid}/approve", headers=_hdr(art["access_token"]), json={}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(list(pool.map(_approve, app_ids)))

    assert statuses == [200, 409]
    prod_after = client.get(f"/api/products/{prod['id']}", headers=_hdr(art["access_token"])).json()
    assert prod_after["available_stock"] == 4
    assert prod_after["reserved_stock"] == 6


def test_simulated_outreach_and_ai_context_privacy(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    art = _reg(client, "outreach_art@example.com", role="artisan")
    prod = _create_sambalpuri_product(client, art["access_token"], stock=10)
    matches = client.post(f"/api/products/{prod['id']}/matches", headers=_hdr(art["access_token"])).json()
    wb004 = next(m for m in matches if m["buyer_code"] == "WB004")

    draft = client.post(
        "/api/outreach/drafts",
        headers=_hdr(art["access_token"]),
        json={
            "product_id": prod["id"],
            "buyer_profile_id": wb004["buyer_profile_id"],
            "match_id": wb004["match_id"],
            "proposed_quantity": 10,
            "proposed_unit_price_paise": 350000,
        },
    )
    assert draft.status_code == 201
    dj = draft.json()
    assert dj["is_simulated"] is True
    assert dj["status"] == "PENDING_APPROVAL"
    # Never expose private cost (2200) or floor (3000) in outreach message
    assert "2200" not in dj["draft_message"]
    assert "3000" not in dj["draft_message"]

    # Approve outreach -> SIMULATED_SENT
    app = client.post(
        f"/api/approvals/{dj['approval_request_id']}/approve",
        headers=_hdr(art["access_token"]),
        json={"reason": "Send simulated outreach"},
    )
    assert app.status_code == 200
    assert app.json()["status"] == "EXECUTED"
    listed = client.get("/api/outreach", headers=_hdr(art["access_token"])).json()
    assert listed[0]["status"] == "SIMULATED_SENT"

    # AI chat with sanitized context omits private cost/floor while injecting matches
    chat_res = client.post(
        "/api/chat",
        headers=_hdr(art["access_token"]),
        json={"message": "Who are my best buyers?", "product_id": prod["id"]},
    )
    assert chat_res.status_code == 200
    reply = chat_res.json()["reply"]
    assert "WB004" in reply
    assert "220000" not in reply
    assert "300000" not in reply

    # Voice proposal creates PENDING_APPROVAL rather than executing directly
    vp = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(art["access_token"]),
        json={
            "proposed_action": "buyer_outreach",
            "product_id": prod["id"],
            "quantity": 10,
            "unit_price_paise": 350000,
            "spoken_transcript": "हाँ WB004 को प्रस्ताव भेजें",
        },
    )
    assert vp.status_code == 201
    assert vp.json()["status"] == "PENDING_APPROVAL"
