"""Object-level authorization (IDOR) regression suite across listings, images, fingerprints,
negotiations, commissions, agent actions, and admin endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, make_image_bytes, register_and_login


def test_idor_across_all_resources(client: TestClient):
    weaver_a = register_and_login(client, "wa@test.example", "weaver")
    weaver_b = register_and_login(client, "wb@test.example", "weaver")
    buyer_a = register_and_login(client, "ba@test.example", "buyer")
    buyer_b = register_and_login(client, "bb@test.example", "buyer")

    wah = auth_headers(weaver_a["access"])
    wbh = auth_headers(weaver_b["access"])
    bah = auth_headers(buyer_a["access"])
    bbh = auth_headers(buyer_b["access"])

    # --- Images & Draft Listings ---
    img_a = client.post(
        "/api/v1/images",
        headers=wah,
        data={"purpose": "listing"},
        files={"file": ("a.png", make_image_bytes("PNG"), "image/png")},
    ).json()["id"]

    # Weaver B cannot get presigned URL for Weaver A's private image, nor attach it to Weaver B's listing.
    assert client.get(f"/api/v1/images/{img_a}/url", headers=wbh).status_code == 403
    assert client.get(f"/api/v1/images/{img_a}/url", headers=bbh).status_code == 403
    steal_img = client.post(
        "/api/v1/listings",
        headers=wbh,
        json={
            "title": "Stolen Image Listing",
            "material": "Cotton",
            "price_paise": 500_000,
            "price_floor_paise": 450_000,
            "image_ids": [img_a],
        },
    )
    assert steal_img.status_code == 403

    draft_a = client.post(
        "/api/v1/listings",
        headers=wah,
        json={
            "title": "Weaver A Secret Draft",
            "material": "Silk",
            "price_paise": 1_000_000,
            "price_floor_paise": 900_000,
            "image_ids": [img_a],
        },
    ).json()["id"]

    # Weaver B cannot view, edit, approve, publish, or archive Weaver A's listing.
    assert client.get(f"/api/v1/listings/{draft_a}", headers=wbh).status_code == 404
    assert client.patch(f"/api/v1/listings/{draft_a}", headers=wbh, json={"title": "Hacked"}).status_code == 403
    assert client.post(f"/api/v1/listings/{draft_a}/approve", headers=wbh).status_code == 403
    assert client.post(f"/api/v1/listings/{draft_a}/publish", headers=wbh).status_code == 403
    assert client.post(f"/api/v1/listings/{draft_a}/archive", headers=wbh).status_code == 403

    # --- Agent Actions ---
    act_a = client.post(
        "/api/v1/agent/propose/price", headers=wah, json={"listing_id": draft_a}
    ).json()["id"]
    assert client.post(f"/api/v1/agent/actions/{act_a}/decide", headers=wbh, json={"approve": True}).status_code == 403
    assert client.post("/api/v1/agent/propose/price", headers=wbh, json={"listing_id": draft_a}).status_code == 403

    # Publish Weaver A's listing legitimately so we can test negotiation & commission IDOR.
    client.post(f"/api/v1/listings/{draft_a}/approve", headers=wah)
    client.post(f"/api/v1/listings/{draft_a}/publish", headers=wah)

    # --- Negotiations ---
    neg = client.post(
        "/api/v1/negotiations",
        headers=bah,
        json={"listing_id": draft_a, "offer_paise": 950_000, "message": "Hi"},
    ).json()["id"]

    # Outsider Buyer B and Weaver B cannot view, counter, accept, or reject Buyer A <-> Weaver A negotiation.
    assert client.get(f"/api/v1/negotiations/{neg}", headers=bbh).status_code == 403
    assert client.get(f"/api/v1/negotiations/{neg}", headers=wbh).status_code == 403
    offer_b = client.post(f"/api/v1/negotiations/{neg}/offers", headers=bbh, json={"amount_paise": 960_000})
    assert offer_b.status_code == 403
    assert client.post(f"/api/v1/negotiations/{neg}/reject", headers=bbh).status_code == 403
    assert client.post(f"/api/v1/negotiations/{neg}/accept", headers=wbh).status_code == 403
    # Buyer A cannot accept their own negotiation (weaver-only approval gate!).
    assert client.post(f"/api/v1/negotiations/{neg}/accept", headers=bah).status_code == 403

    # --- Commissions / Escrow ---
    comm = client.post(
        "/api/v1/commissions",
        headers=auth_headers(buyer_a["access"], idem="idem-create-ca"),
        json={"listing_id": draft_a},
    ).json()["id"]

    # Outsider Buyer B cannot read, fund, cancel, or dispute Buyer A's commission.
    assert client.get(f"/api/v1/commissions/{comm}", headers=bbh).status_code == 403
    fund_b = client.post(
        f"/api/v1/commissions/{comm}/fund", headers=auth_headers(buyer_b["access"], idem="idem-b-fund")
    )
    assert fund_b.status_code == 403
    assert (
        client.post(
            f"/api/v1/commissions/{comm}/cancel",
            headers=auth_headers(buyer_b["access"], idem="idem-b-cancel"),
            json={"reason": "hijack"},
        ).status_code
        == 403
    )
    disp_b = client.post(f"/api/v1/commissions/{comm}/dispute", headers=bbh, json={"reason": "hijack dispute"})
    assert disp_b.status_code == 403

    # Weaver B cannot attach fingerprint or submit progress on Weaver A's commission.
    fp_b_img = client.post(
        "/api/v1/images",
        headers=wbh,
        data={"purpose": "fingerprint"},
        files={"file": ("fp.png", make_image_bytes("PNG"), "image/png")},
    ).json()["id"]
    fp_b = client.post("/api/v1/fingerprints", headers=wbh, json={"image_id": fp_b_img}).json()["id"]
    att_wb = client.post(
        f"/api/v1/commissions/{comm}/attach-fingerprint", headers=wbh, json={"fingerprint_id": fp_b}
    )
    assert att_wb.status_code == 403
    # Weaver A also cannot attach Weaver B's fingerprint!
    att_wa = client.post(
        f"/api/v1/commissions/{comm}/attach-fingerprint", headers=wah, json={"fingerprint_id": fp_b}
    )
    assert att_wa.status_code == 403

    # --- Admin endpoints blocked for weavers and buyers ---
    for h in (wah, bah):
        assert client.get("/api/v1/admin/audit-logs", headers=h).status_code == 403
        assert client.get("/api/v1/admin/disputes", headers=h).status_code == 403
