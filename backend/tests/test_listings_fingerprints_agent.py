from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core import config as config_mod
from tests.conftest import auth_headers, make_image_bytes, register_and_login


def test_listing_weaver_approval_gate_and_reprice_resets_to_draft(client: TestClient):
    weaver = register_and_login(client, "w_gate@test.example", "weaver")
    buyer = register_and_login(client, "b_gate@test.example", "buyer")
    wh = auth_headers(weaver["access"])

    created = client.post(
        "/api/v1/listings",
        headers=wh,
        json={
            "title": "Handwoven Pochampally Ikat Saree",
            "description": "Natural-dyed mulberry silk ikat",
            "material": "Mulberry Silk",
            "weave_type": "Double Ikat",
            "price_paise": 2_000_000,
            "price_floor_paise": 1_800_000,
            "max_discount_bps": 1000,
            "lead_time_days": 20,
        },
    )
    assert created.status_code == 201
    lid = created.json()["id"]
    assert created.json()["status"] == "draft"

    # Cannot skip weaver approval and publish straight from draft!
    skip = client.post(f"/api/v1/listings/{lid}/publish", headers=wh)
    assert skip.status_code == 409

    # Draft listing is invisible to buyers.
    assert client.get(f"/api/v1/listings/{lid}", headers=auth_headers(buyer["access"])).status_code == 404

    # Approve -> Publish succeeds.
    assert client.post(f"/api/v1/listings/{lid}/approve", headers=wh).json()["status"] == "approved"
    pub = client.post(f"/api/v1/listings/{lid}/publish", headers=wh)
    assert pub.status_code == 200 and pub.json()["status"] == "published"

    # Buyer sees public fields ONLY — private price_floor_paise & max_discount_bps are omitted!
    buyer_view = client.get(f"/api/v1/listings/{lid}", headers=auth_headers(buyer["access"])).json()
    assert "price_floor_paise" not in buyer_view
    assert "max_discount_bps" not in buyer_view

    # Changing a commercial field (price) resets the listing back to DRAFT so fresh weaver approval is required.
    edited = client.patch(f"/api/v1/listings/{lid}", headers=wh, json={"price_paise": 2_200_000})
    assert edited.status_code == 200
    assert edited.json()["status"] == "draft"


def test_fingerprint_classifier_gate_and_similarity_verification(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    weaver = register_and_login(client, "w_fp@test.example", "weaver")
    buyer = register_and_login(client, "b_fp@test.example", "buyer")
    wh = auth_headers(weaver["access"])
    bh = auth_headers(buyer["access"])

    patch_a = make_image_bytes("PNG", color=(190, 30, 50), checker=False)
    img_resp = client.post(
        "/api/v1/images", headers=wh, data={"purpose": "fingerprint"}, files={"file": ("a.png", patch_a, "image/png")}
    )
    img_id = img_resp.json()["id"]

    # 1. Classifier flags powerloom -> registration MUST be rejected before storing fingerprint.
    monkeypatch.setenv("WEAVEID_ML_STUB_CLASSIFIER_LABEL", "powerloom")
    config_mod.get_settings.cache_clear()
    rej = client.post("/api/v1/fingerprints", headers=wh, json={"image_id": img_id})
    assert rej.status_code == 422
    assert rej.json()["error"]["code"] == "classifier_rejected"

    # 2. Classifier confirms handloom -> registered in pgvector/embedding store.
    monkeypatch.setenv("WEAVEID_ML_STUB_CLASSIFIER_LABEL", "handloom")
    monkeypatch.setenv("WEAVEID_ML_STUB_CLASSIFIER_SCORE", "0.96")
    config_mod.get_settings.cache_clear()

    listing = client.post(
        "/api/v1/listings",
        headers=wh,
        json={"title": "Chanderi Sari", "material": "Silk", "price_paise": 1_500_000, "price_floor_paise": 1_350_000},
    ).json()
    client.post(f"/api/v1/listings/{listing['id']}/approve", headers=wh)
    client.post(f"/api/v1/listings/{listing['id']}/publish", headers=wh)

    fp = client.post(
        "/api/v1/fingerprints", headers=wh, json={"image_id": img_id, "listing_id": listing["id"]}
    )
    assert fp.status_code == 201, fp.text
    fp_id = fp.json()["id"]

    # 3. Buyer re-photographs the SAME patch (even re-encoded as JPEG!) -> similarity >= threshold -> passed=True.
    same_patch_jpeg = make_image_bytes("JPEG", color=(190, 30, 50), checker=False)
    probe_same = client.post(
        "/api/v1/images",
        headers=bh,
        data={"purpose": "delivery"},
        files={"file": ("probe1.jpg", same_patch_jpeg, "image/jpeg")},
    ).json()["id"]
    ver_ok = client.post(f"/api/v1/fingerprints/{fp_id}/verify", headers=bh, json={"probe_image_id": probe_same})
    assert ver_ok.status_code == 200
    assert ver_ok.json()["passed"] is True
    assert ver_ok.json()["similarity"] >= 0.90

    # 4. Buyer photographs a DIFFERENT fabric -> low similarity -> passed=False.
    diff_patch = make_image_bytes("PNG", color=(10, 40, 210), checker=True)
    probe_diff = client.post(
        "/api/v1/images",
        headers=bh,
        data={"purpose": "delivery"},
        files={"file": ("probe2.png", diff_patch, "image/png")},
    ).json()["id"]
    ver_bad = client.post(f"/api/v1/fingerprints/{fp_id}/verify", headers=bh, json={"probe_image_id": probe_diff})
    assert ver_bad.status_code == 200
    assert ver_bad.json()["passed"] is False


def test_agent_proposals_require_explicit_weaver_approval_and_scoped_token_blocks_binding_calls(client: TestClient):
    weaver = register_and_login(client, "w_agent@test.example", "weaver")
    wh = auth_headers(weaver["access"])

    # Mint an agent-scoped token (e.g. for an autonomous agent runtime).
    at = client.post("/api/v1/auth/agent-token", headers=wh)
    assert at.status_code == 200
    agent_h = auth_headers(at.json()["access_token"])

    # Agent token CAN propose a listing draft (non-binding).
    prop = client.post(
        "/api/v1/agent/propose/listing",
        headers=agent_h,
        json={
            "craft_notes": "Pure zari korvai border",
            "material": "Zari Silk",
            "weave_type": "Korvai",
            "lead_time_days": 25,
        },
    )
    assert prop.status_code == 201
    act_id = prop.json()["id"]
    assert prop.json()["status"] == "proposed"

    # Nothing exists in weaver listings yet!
    assert client.get("/api/v1/listings/mine", headers=wh).json() == []

    # Agent token CANNOT approve its own proposal, create/publish listings, or read /auth/me!
    decide_res = client.post(f"/api/v1/agent/actions/{act_id}/decide", headers=agent_h, json={"approve": True})
    assert decide_res.status_code == 403
    assert client.get("/api/v1/auth/me", headers=agent_h).status_code == 403

    # Human weaver approves the proposal -> creates a DRAFT listing (still requires approve + publish to go live).
    decided = client.post(f"/api/v1/agent/actions/{act_id}/decide", headers=wh, json={"approve": True})
    assert decided.status_code == 200
    assert decided.json()["status"] == "executed"
    listing_id = decided.json()["result"]["listing_id"]
    assert client.get(f"/api/v1/listings/{listing_id}", headers=wh).json()["status"] == "draft"
