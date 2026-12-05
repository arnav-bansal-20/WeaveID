"""Phase 10 tests: 123 catalogue items, all 8 collections, Everyday Sarees, sorting, and Seller-to-Buyer sync."""

from __future__ import annotations

import io
from collections import Counter

from PIL import Image


def _reg(client, email: str, role: str, name: str) -> dict:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": name,
            "role": role,
            "preferred_language": "en",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _png_bytes() -> bytes:
    im = Image.new("RGB", (64, 64), (114, 47, 55))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_catalogue_123_collections_everyday_sarees_and_sorting(test_db_and_client):
    client, _sess, _settings = test_db_and_client

    all_res = client.get("/api/catalogue?page=1&page_size=200")
    assert all_res.status_code == 200
    data = all_res.json()
    assert data["total"] == 123
    items = data["items"]
    assert len(items) == 123

    col_counts = Counter(it["collection"] for it in items)
    assert col_counts == {
        "regional_state": 56,
        "regional_union_territory": 16,
        "signature_sarees": 9,
        "signature_kurtas": 9,
        "everyday_sarees": 9,
        "everyday_womenswear": 9,
        "everyday_menswear": 9,
        "festive": 6,
    }

    # Verify all 123 image URLs serve HTTP 200
    for it in items:
        img_res = client.get(it["image_url"])
        assert img_res.status_code == 200, f"Image URL failed for {it['id']}: {it['image_url']}"

    # Verify Everyday Sarees W091-W099 distinct from Signature Sarees
    es = client.get("/api/catalogue?collection=everyday_sarees&page_size=50").json()
    assert es["total"] == 9
    assert [i["id"] for i in es["items"]] == [f"W09{n}" for n in range(1, 10)]

    ss = client.get("/api/catalogue?collection=signature_sarees&page_size=50").json()
    assert ss["total"] == 9
    assert set(i["id"] for i in es["items"]).isdisjoint(set(i["id"] for i in ss["items"]))

    # Verify everyday & regional group aliases
    ev_all = client.get("/api/catalogue?collection=everyday&page_size=50").json()
    assert ev_all["total"] == 27
    reg_all = client.get("/api/catalogue?collection=regional&page_size=100").json()
    assert reg_all["total"] == 72

    # Verify sorting
    asc = client.get("/api/catalogue?sort=price_asc&page_size=123").json()["items"]
    prices_asc = [i["reference_price_paise"] for i in asc]
    assert prices_asc == sorted(prices_asc)

    desc = client.get("/api/catalogue?sort=price_desc&page_size=123").json()["items"]
    prices_desc = [i["reference_price_paise"] for i in desc]
    assert prices_desc == sorted(prices_desc, reverse=True)


def test_seller_to_buyer_lifecycle_sync_and_privacy(test_db_and_client):
    client, _sess, _settings = test_db_and_client
    seller = _reg(client, "sync_seller@weaveid.in", "artisan", "Sync Weaver")
    buyer = _reg(client, "sync_buyer@weaveid.in", "buyer", "Sync Buyer")

    # 1. Create draft product + upload photo
    prod = client.post(
        "/api/products",
        headers=_hdr(seller["access_token"]),
        json={
            "name": "Sync Heritage Tussar Saree",
            "clothing_category": "Saree",
            "fabric_material": "Tussar Silk",
            "textile_style": "Gicha Weave",
            "region": "Bhagalpur, Bihar",
            "colour": "Ivory & Maroon",
            "description": "Handcrafted Bihar silk.",
            "manufacturing_claim": "handwoven",
            "production_cost_paise": 250000,
            "asking_price_paise": 450000,
            "minimum_acceptable_price_paise": 380000,
            "max_discount_pct": "10.00",
            "available_stock": 6,
            "production_time_days": 12,
        },
    )
    assert prod.status_code == 201, prod.text
    pid = prod.json()["id"]

    up = client.post(
        f"/api/products/{pid}/images",
        headers=_hdr(seller["access_token"]),
        files={"file": ("swatch.png", _png_bytes(), "image/png")},
    )
    assert up.status_code == 201

    # Draft must NEVER appear in buyer feed
    buyer_feed = client.get("/api/products", headers=_hdr(buyer["access_token"])).json()
    assert all(p["id"] != pid for p in buyer_feed)
    assert client.get(f"/api/products/{pid}", headers=_hdr(buyer["access_token"])).status_code == 403

    # 2. Approve & publish -> appears in buyer feed with zero cost/floor fields
    card = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(seller["access_token"]),
        json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 6, "unit_price_paise": 450000},
    ).json()
    assert (
        client.post(
            f"/api/approvals/{card['approval_id']}/approve",
            headers=_hdr(seller["access_token"]),
            json={"reason": "Publish live"},
        ).status_code
        == 200
    )

    pub_feed = client.get("/api/products", headers=_hdr(buyer["access_token"])).json()
    match = next((p for p in pub_feed if p["id"] == pid), None)
    assert match is not None
    assert match["asking_price_paise"] == 450000
    assert match["available_stock"] == 6
    assert "production_cost_paise" not in match
    assert "minimum_acceptable_price_paise" not in match
    assert "max_discount_pct" not in match

    # 3. Seller updates price & stock -> reflected immediately in buyer feed
    upd = client.patch(
        f"/api/products/{pid}",
        headers=_hdr(seller["access_token"]),
        json={"asking_price_paise": 490000, "available_stock": 3},
    )
    assert upd.status_code == 200
    detail = client.get(f"/api/products/{pid}", headers=_hdr(buyer["access_token"])).json()
    assert detail["asking_price_paise"] == 490000
    assert detail["available_stock"] == 3

    # 4. Seller unpublishes -> disappears immediately from buyer feed & detail returns 403
    unpub = client.patch(
        f"/api/products/{pid}",
        headers=_hdr(seller["access_token"]),
        json={"listing_status": "draft"},
    )
    assert unpub.status_code == 200
    feed_after = client.get("/api/products", headers=_hdr(buyer["access_token"])).json()
    assert all(p["id"] != pid for p in feed_after)
    assert client.get(f"/api/products/{pid}", headers=_hdr(buyer["access_token"])).status_code == 403
