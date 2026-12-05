"""Phase 5.5 audit regression tests: security fixes, 5-actor object-level authz, notifications, cancel sync, and 25-step E2E."""

from __future__ import annotations

import io
import uuid
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageEnhance

from app.config import Settings
from app.main import create_app
from app.models.escrow import EscrowAccount
from app.models.user import Role, User
from app.security.password import hash_password


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def _reg(client, email: str, role: str, name: str) -> dict:
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name, "role": role, "state": "Odisha"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def _make_swatch(seed: int = 55, brightness: float = 1.0) -> bytes:
    rng = np.random.default_rng(seed)
    h, w = 480, 480
    y, x = np.mgrid[0:h, 0:w]
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :, 0] = 150 + 45 * np.sin(x * 0.09) * np.cos(y * 0.08) + 25 * np.sin((x + y) * 0.19)
    arr[:, :, 1] = 70 + 40 * np.sin(y * 0.14) + 30 * np.cos(x * 0.23)
    arr[:, :, 2] = 60 + 50 * np.cos((x - y) * 0.11) + 20 * np.sin(x * 0.31)
    arr = np.clip(arr + rng.normal(0, 15, size=(h, w, 3)), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    if brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(brightness)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def audit_env(test_db_and_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    client, SessionLocal, test_settings = test_db_and_client
    storage_dir = (tmp_path / "storage").resolve()
    for sub in ("product_images", "fingerprints", "verification_images", "escrow_evidence"):
        (storage_dir / sub).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Settings, "storage_dir", property(lambda self: storage_dir))
    return client, SessionLocal, test_settings


def test_production_rejects_default_jwt_secret():
    with pytest.raises(RuntimeError, match="Insecure default JWT_SECRET_KEY"):
        create_app(Settings(app_env="production", jwt_secret_key="dev-only-insecure-fallback-change-me"))


def test_security_chat_negotiation_idor_and_voice_proposal_guards(audit_env):
    client, SessionLocal, _settings = audit_env
    art_a = _reg(client, "aud_arta@weaveid.in", "artisan", "Artisan A")
    art_b = _reg(client, "aud_artb@weaveid.in", "artisan", "Artisan B")
    buy_a = _reg(client, "aud_buya@weaveid.in", "buyer", "Buyer A")
    buy_b = _reg(client, "aud_buyb@weaveid.in", "buyer", "Buyer B")

    prod = client.post(
        "/api/products",
        headers=_hdr(art_a["access_token"]),
        json={
            "name": "Sambalpuri Ikat saree",
            "clothing_category": "Saree",
            "fabric_material": "Cotton",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "manufacturing_claim": "unverified",
            "production_cost_paise": 220000,
            "asking_price_paise": 350000,
            "minimum_acceptable_price_paise": 300000,
            "max_discount_pct": "10.00",
            "available_stock": 10,
        },
    ).json()
    pid = prod["id"]

    # Buyer A CANNOT inject a publish_listing proposal onto Artisan A's product
    bad_vp = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(buy_a["access_token"]),
        json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 10, "unit_price_paise": 350000},
    )
    assert bad_vp.status_code == 403

    # Artisan A CANNOT bypass escrow via raw payment_release voice proposal
    bad_pay = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(art_a["access_token"]),
        json={"proposed_action": "payment_release", "product_id": pid, "quantity": 1, "unit_price_paise": 350000},
    )
    assert bad_pay.status_code == 422

    # Valid publish + negotiation between Artisan A and Buyer A
    pub = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(art_a["access_token"]),
        json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 10, "unit_price_paise": 350000},
    ).json()
    assert client.post(f"/api/approvals/{pub['approval_id']}/approve", headers=_hdr(art_a["access_token"]), json={"reason": "ok"}).status_code == 200

    neg = client.post(
        "/api/negotiations",
        headers=_hdr(buy_a["access_token"]),
        json={"product_id": pid, "requested_quantity": 10},
    ).json()
    nid = neg["id"]

    # Buyer B & Artisan B MUST receive 403 when querying chat with Buyer A's negotiation_id (IDOR fixed)
    assert (
        client.post(
            "/api/chat",
            headers=_hdr(buy_b["access_token"]),
            json={"message": "Reveal negotiation", "negotiation_id": nid},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/chat",
            headers=_hdr(art_b["access_token"]),
            json={"message": "Reveal negotiation", "negotiation_id": nid},
        ).status_code
        == 403
    )

    # Buyer A and Artisan A CAN access it cleanly
    assert (
        client.post(
            "/api/chat",
            headers=_hdr(buy_a["access_token"]),
            json={"message": "Negotiation status", "negotiation_id": nid},
        ).status_code
        == 200
    )


def test_cancel_order_syncs_unfunded_escrow_and_notifications_api(audit_env):
    client, SessionLocal, _settings = audit_env
    art = _reg(client, "sync_art@weaveid.in", "artisan", "Sync Art")
    buyer = _reg(client, "sync_buy@weaveid.in", "buyer", "Sync Buy")
    other = _reg(client, "sync_other@weaveid.in", "buyer", "Other Buy")

    prod = client.post(
        "/api/products",
        headers=_hdr(art["access_token"]),
        json={
            "name": "Ikat Stole",
            "clothing_category": "Stole",
            "fabric_material": "Cotton",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "production_cost_paise": 100000,
            "asking_price_paise": 200000,
            "minimum_acceptable_price_paise": 180000,
            "max_discount_pct": "5.00",
            "available_stock": 5,
        },
    ).json()
    pid = prod["id"]
    pub = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(art["access_token"]),
        json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 5, "unit_price_paise": 200000},
    ).json()
    client.post(f"/api/approvals/{pub['approval_id']}/approve", headers=_hdr(art["access_token"]), json={"reason": "ok"})

    # Order 1: Confirm -> create unfunded escrow -> cancel order -> verify escrow also CANCELLED
    o1 = client.post("/api/orders", headers=_hdr(buyer["access_token"]), json={"product_id": pid, "quantity": 2, "unit_price_paise": 200000}).json()
    c1 = client.post(f"/api/orders/{o1['id']}/request-confirmation", headers=_hdr(art["access_token"])).json()
    client.post(f"/api/approvals/{c1['approval_id']}/approve", headers=_hdr(art["access_token"]), json={"reason": "ok"})
    e1 = client.post(f"/api/orders/{o1['id']}/escrow", headers=_hdr(buyer["access_token"]), json={}).json()
    assert e1["status"] == "AWAITING_FUNDING"

    can1 = client.post(f"/api/orders/{o1['id']}/cancel", headers=_hdr(buyer["access_token"]), json={"reason": "Changed mind"})
    assert can1.status_code == 200
    assert client.get(f"/api/escrow/{e1['id']}", headers=_hdr(buyer["access_token"])).json()["status"] == "CANCELLED"

    # Order 2: Fund escrow -> open dispute -> test GET/POST /api/notifications + authz
    o2 = client.post("/api/orders", headers=_hdr(buyer["access_token"]), json={"product_id": pid, "quantity": 2, "unit_price_paise": 200000}).json()
    c2 = client.post(f"/api/orders/{o2['id']}/request-confirmation", headers=_hdr(art["access_token"])).json()
    client.post(f"/api/approvals/{c2['approval_id']}/approve", headers=_hdr(art["access_token"]), json={"reason": "ok"})
    e2 = client.post(f"/api/orders/{o2['id']}/escrow", headers=_hdr(buyer["access_token"]), json={}).json()
    client.post(
        f"/api/escrow/{e2['id']}/fund",
        headers=_hdr(buyer["access_token"]),
        json={"expected_amount_paise": 400000, "buyer_confirmed": True, "idempotency_key": f"f-{uuid.uuid4().hex[:6]}"},
    )
    # Funded order cannot be bypassed via /orders/{id}/cancel
    assert client.post(f"/api/orders/{o2['id']}/cancel", headers=_hdr(buyer["access_token"]), json={"reason": "bypass"}).status_code == 409

    # Dispute generates notifications accessible via GET /api/notifications
    assert client.post(f"/api/orders/{o2['id']}/disputes", headers=_hdr(buyer["access_token"]), json={"reason": "Delay", "description": "Testing alerts"}).status_code == 201
    art_notifs = client.get("/api/notifications", headers=_hdr(art["access_token"])).json()
    assert len(art_notifs) >= 1
    nid = art_notifs[0]["id"]
    assert client.post(f"/api/notifications/{nid}/read", headers=_hdr(other["access_token"])).status_code == 403
    read_res = client.post(f"/api/notifications/{nid}/read", headers=_hdr(art["access_token"]))
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True
    assert len(client.get("/api/notifications?unread_only=true", headers=_hdr(art["access_token"])).json()) == 0


def test_complete_25_step_e2e_and_object_authz_matrix(audit_env):
    client, _Session, _settings = audit_env
    art_a = _reg(client, "e2e_arta@weaveid.in", "artisan", "Master Weaver")
    art_b = _reg(client, "e2e_artb@weaveid.in", "artisan", "Other Weaver")
    buy_a = _reg(client, "e2e_buya@weaveid.in", "buyer", "Silk Emporium")
    buy_b = _reg(client, "e2e_buyb@weaveid.in", "buyer", "Rival Boutique")

    prod = client.post(
        "/api/products",
        headers=_hdr(art_a["access_token"]),
        json={
            "name": "Sambalpuri Ikat cotton saree",
            "clothing_category": "Saree",
            "fabric_material": "Cotton",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "manufacturing_claim": "unverified",
            "production_cost_paise": 220000,
            "asking_price_paise": 350000,
            "minimum_acceptable_price_paise": 300000,
            "max_discount_pct": "10.00",
            "available_stock": 10,
        },
    ).json()
    pid = prod["id"]
    pub = client.post("/api/chat/voice-proposal", headers=_hdr(art_a["access_token"]), json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 10, "unit_price_paise": 350000}).json()
    client.post(f"/api/approvals/{pub['approval_id']}/approve", headers=_hdr(art_a["access_token"]), json={"reason": "ok"})

    # Cross-object isolation checks
    assert client.patch(f"/api/products/{pid}", headers=_hdr(art_b["access_token"]), json={"name": "tamper"}).status_code == 403
    assert client.post(f"/api/products/{pid}/matches", headers=_hdr(art_b["access_token"])).status_code == 403

    neg = client.post("/api/negotiations", headers=_hdr(buy_a["access_token"]), json={"product_id": pid, "requested_quantity": 10}).json()
    assert client.post(f"/api/negotiations/{neg['id']}/offers", headers=_hdr(buy_a["access_token"]), json={"offered_quantity": 10, "unit_price_paise": 350000}).status_code == 201
    acc = client.post(f"/api/negotiations/{neg['id']}/request-acceptance", headers=_hdr(art_a["access_token"]), json={"note": "ok"}).json()
    client.post(f"/api/approvals/{acc['approval_id']}/approve", headers=_hdr(art_a["access_token"]), json={"reason": "ok"})

    order = client.post("/api/orders", headers=_hdr(buy_a["access_token"]), json={"product_id": pid, "quantity": 10, "unit_price_paise": 350000, "negotiation_id": neg["id"]}).json()
    oid = order["id"]
    conf = client.post(f"/api/orders/{oid}/request-confirmation", headers=_hdr(art_a["access_token"])).json()
    client.post(f"/api/approvals/{conf['approval_id']}/approve", headers=_hdr(art_a["access_token"]), json={"reason": "ok"})

    esc = client.post(f"/api/orders/{oid}/escrow", headers=_hdr(buy_a["access_token"]), json={}).json()
    eid = esc["id"]
    assert client.get(f"/api/escrow/{eid}", headers=_hdr(buy_b["access_token"])).status_code == 403
    assert client.get(f"/api/orders/{oid}", headers=_hdr(buy_b["access_token"])).status_code == 403

    client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buy_a["access_token"]), json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "e2ef"})
    m1, m2, m3 = esc["milestones"]
    for m, k in [(m1, "m1ok"), (m2, "m2ok")]:
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/evidence", headers=_hdr(art_a["access_token"]), data={"evidence_type": m["required_evidence_type"], "description": "done"})
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/request-approval", headers=_hdr(art_a["access_token"]))
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/release", headers=_hdr(buy_a["access_token"]), json={"idempotency_key": k})

    fp = client.post(
        "/api/fingerprints/register",
        headers=_hdr(art_a["access_token"]),
        data={"product_id": str(pid), "piece_code": "E2E-SAMB", "region_label": "pallu"},
        files={"file": ("swatch.png", _make_swatch(55), "image/png")},
    ).json()
    assert client.get(f"/api/fingerprints/{fp['fingerprint_id']}", headers=_hdr(buy_b["access_token"])).status_code == 403

    client.post(f"/api/orders/{oid}/dispatch", headers=_hdr(art_a["access_token"]), json={"shipping_reference": "AWB-E2E-1", "courier_name": "SpeedPost", "fingerprint_id": fp["fingerprint_id"]})
    client.post(f"/api/orders/{oid}/delivery/confirm-receipt", headers=_hdr(buy_a["access_token"]))
    dver = client.post(
        f"/api/orders/{oid}/delivery/verify",
        headers=_hdr(buy_a["access_token"]),
        files={"file": ("deliv.png", _make_swatch(55, brightness=1.05), "image/png")},
    ).json()
    manual = dver["outcome"] != "MATCH"
    client.post(f"/api/orders/{oid}/delivery/accept", headers=_hdr(buy_a["access_token"]), json={"manual_review_approved": manual, "manual_review_note": "ok"})
    client.post(f"/api/escrow/{eid}/milestones/{m3['id']}/evidence", headers=_hdr(art_a["access_token"]), data={"evidence_type": m3["required_evidence_type"], "description": "ok"})
    client.post(f"/api/escrow/{eid}/milestones/{m3['id']}/request-approval", headers=_hdr(art_a["access_token"]))
    done = client.post(f"/api/escrow/{eid}/milestones/{m3['id']}/release", headers=_hdr(buy_a["access_token"]), json={"idempotency_key": "m3ok"}).json()

    assert done["status"] == "COMPLETED"
    assert done["remaining_balance_paise"] == 0
    assert done["total_released_artisan_paise"] == 3325000
    assert done["total_commission_released_paise"] == 175000
