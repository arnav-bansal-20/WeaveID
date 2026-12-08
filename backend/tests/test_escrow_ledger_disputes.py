"""Phase 5 test suite: simulated milestone escrow, delivery verification, ledger, and disputes."""

from __future__ import annotations

import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance, ImageFilter
from sqlalchemy import text

from app.config import Settings
from app.models.ai_approval import ApprovalRequest
from app.models.escrow import EscrowAccount, EscrowMilestone, LocalNotification, TransactionEvent
from app.models.marketplace import Order, ProductInventory
from app.models.user import Role, User
from app.security.password import hash_password
from app.services.escrow_service import compute_milestone_amounts
from app.services.ledger_service import reconcile_escrow_account, verify_events_chain


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def _reg(client: TestClient, email: str, role: str = "artisan", full_name: str = "Test User") -> dict:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": full_name,
            "role": role,
            "state": "Odisha",
            "city": "Sambalpur",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _create_admin_token(client: TestClient, SessionLocal, email: str = "admin_p5@weaveid.in") -> tuple[int, str]:
    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == email).first()
        if existing is None:
            role = db.query(Role).filter(Role.name == "admin").one()
            u = User(
                email=email,
                password_hash=hash_password("AdminPass!123"),
                full_name="Phase5 Admin",
                role_id=role.id,
                is_active=True,
            )
            db.add(u)
            db.commit()
            db.refresh(u)
        else:
            u = existing
    login_res = client.post("/api/auth/login", json={"email": email, "password": "AdminPass!123"})
    assert login_res.status_code == 200, login_res.text
    return u.id, login_res.json()["access_token"]


def _textured_png(seed: int = 77, brightness: float = 1.0, crop_shift: bool = False, blur: bool = False) -> bytes:
    rng = np.random.default_rng(seed)
    h, w = 512, 512
    y, x = np.mgrid[0:h, 0:w]
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :, 0] = 150 + 45 * np.sin(x * 0.09) * np.cos(y * 0.08) + 25 * np.sin((x + y) * 0.19)
    arr[:, :, 1] = 70 + 40 * np.sin(y * 0.14) + 30 * np.cos(x * 0.23)
    arr[:, :, 2] = 60 + 50 * np.cos((x - y) * 0.11) + 20 * np.sin(x * 0.31)
    arr = np.clip(arr + rng.normal(0, 15, size=(h, w, 3)), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    if brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(brightness)
    if crop_shift:
        img = img.crop((4, 4, w - 4, h - 4)).resize((w, h), Image.Resampling.BILINEAR)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(radius=9.0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def p5_env(test_db_and_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    client, SessionLocal, test_settings = test_db_and_client
    storage_dir = (tmp_path / "storage").resolve()
    (storage_dir / "product_images").mkdir(parents=True, exist_ok=True)
    (storage_dir / "fingerprints").mkdir(parents=True, exist_ok=True)
    (storage_dir / "verification_images").mkdir(parents=True, exist_ok=True)
    (storage_dir / "escrow_evidence").mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Settings, "storage_dir", property(lambda self: storage_dir))
    return client, SessionLocal, test_settings


def _setup_published_product_and_order(
    client: TestClient,
    art_tok: str,
    buyer_tok: str | None = None,
    *,
    unit_price_paise: int = 3500000,
    stock: int = 5,
    confirm_order: bool = True,
    simulated_buyer_id: int | None = None,
) -> tuple[int, int, int]:
    prod = client.post(
        "/api/products",
        headers=_hdr(art_tok),
        json={
            "name": "Sambalpuri Double Ikat Saree",
            "clothing_category": "signature_sarees",
            "fabric_material": "Mulberry Silk",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "description": "Traditional Sambalpuri Ikat saree batch",
            "manufacturing_claim": "handwoven",
            "production_cost_paise": int(unit_price_paise * 0.7),
            "asking_price_paise": unit_price_paise,
            "minimum_acceptable_price_paise": int(unit_price_paise * 0.85),
            "max_discount_pct": "10.00",
            "available_stock": stock,
            "production_time_days": 14,
        },
    ).json()
    pid = prod["id"]

    # Publish via voice-proposal + approve
    pub_card = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(art_tok),
        json={"proposed_action": "publish_listing", "product_id": pid, "quantity": stock, "unit_price_paise": unit_price_paise},
    ).json()
    assert (
        client.post(
            f"/api/approvals/{pub_card['approval_id']}/approve",
            headers=_hdr(art_tok),
            json={"reason": "Publish product", "idempotency_key": f"pub-{pid}-{uuid.uuid4().hex[:6]}"},
        ).status_code
        == 200
    )

    fp_resp = client.post(
        "/api/fingerprints/register",
        headers=_hdr(art_tok),
        data={"product_id": str(pid), "piece_code": f"SAMB-{pid}", "region_label": "pallu"},
        files={"file": ("swatch.png", _textured_png(seed=101), "image/png")},
    )
    assert fp_resp.status_code == 201, fp_resp.text
    fp_id = fp_resp.json()["fingerprint_id"]

    if simulated_buyer_id is not None:
        ord_res = client.post(
            "/api/orders",
            headers=_hdr(art_tok),
            json={
                "product_id": pid,
                "buyer_profile_id": simulated_buyer_id,
                "quantity": 1,
                "unit_price_paise": unit_price_paise,
                "simulated_buyer_accepted": True,
            },
        )
    else:
        assert buyer_tok is not None
        ord_res = client.post(
            "/api/orders",
            headers=_hdr(buyer_tok),
            json={"product_id": pid, "quantity": 1, "unit_price_paise": unit_price_paise},
        )
    assert ord_res.status_code == 201, ord_res.text
    oid = ord_res.json()["id"]

    if confirm_order:
        conf = client.post(f"/api/orders/{oid}/request-confirmation", headers=_hdr(art_tok)).json()
        assert (
            client.post(
                f"/api/approvals/{conf['approval_id']}/approve",
                headers=_hdr(art_tok),
                json={"reason": "Confirm order", "idempotency_key": f"conf-{oid}-{uuid.uuid4().hex[:6]}"},
            ).status_code
            == 200
        )

    return pid, fp_id, oid


def test_escrow_creation_commission_rounding_and_duplicates(p5_env):
    client, _Session, _settings = p5_env
    art = _reg(client, "esc_art1@weaveid.in", role="artisan")
    buyer = _reg(client, "esc_buy1@weaveid.in", role="buyer")

    # 1. Draft order cannot create escrow
    _p1, _fp1, draft_oid = _setup_published_product_and_order(
        client, art["access_token"], buyer["access_token"], confirm_order=False
    )
    bad_draft = client.post(f"/api/orders/{draft_oid}/escrow", headers=_hdr(buyer["access_token"]), json={})
    assert bad_draft.status_code == 409

    # 2. Confirmed Sambalpuri order (INR 35,000 = 3,500,000 paise) -> 5% comm (175,000), 3,325,000 entitlement -> 997,500 / 997,500 / 1,330,000
    _p2, _fp2, conf_oid = _setup_published_product_and_order(
        client, art["access_token"], buyer["access_token"], unit_price_paise=3500000, confirm_order=True
    )
    # Invalid milestone sum rejected
    bad_cfg = client.post(
        f"/api/orders/{conf_oid}/escrow",
        headers=_hdr(buyer["access_token"]),
        json={
            "milestones": [
                {"milestone_name": "A", "milestone_type": "YARN_AND_RAW_MATERIALS", "percentage": 40, "required_evidence_type": "raw_material_photo"},
                {"milestone_name": "B", "milestone_type": "FINAL_DELIVERY", "percentage": 40, "required_evidence_type": "delivery_verification_photo"},
            ]
        },
    )
    assert bad_cfg.status_code == 422

    esc = client.post(f"/api/orders/{conf_oid}/escrow", headers=_hdr(buyer["access_token"]), json={})
    assert esc.status_code == 201, esc.text
    ej = esc.json()
    assert ej["status"] == "AWAITING_FUNDING"
    assert ej["total_order_amount_paise"] == 3500000
    assert ej["commission_rate_bps"] == 500
    assert ej["platform_commission_paise"] == 175000
    assert ej["artisan_entitlement_paise"] == 3325000
    assert [m["amount_paise"] for m in ej["milestones"]] == [997500, 997500, 1330000]
    assert sum(m["amount_paise"] for m in ej["milestones"]) == 3325000

    # Duplicate escrow prevention
    dup = client.post(f"/api/orders/{conf_oid}/escrow", headers=_hdr(buyer["access_token"]), json={})
    assert dup.status_code == 409

    # Deterministic rounding remainder goes to final milestone
    odd_split = compute_milestone_amounts(
        100003,
        [{"percentage": 30}, {"percentage": 30}, {"percentage": 40}],
    )
    assert odd_split == [30000, 30000, 40003]
    assert sum(odd_split) == 100003


def test_funding_auth_validation_idempotency_and_milestone_sequence(p5_env):
    client, SessionLocal, _settings = p5_env
    art = _reg(client, "fund_art@weaveid.in", role="artisan")
    buyer = _reg(client, "fund_buy@weaveid.in", role="buyer")
    outsider = _reg(client, "fund_out@weaveid.in", role="buyer")

    _pid, _fp_id, oid = _setup_published_product_and_order(
        client, art["access_token"], buyer["access_token"], unit_price_paise=3500000, confirm_order=True
    )
    esc = client.post(f"/api/orders/{oid}/escrow", headers=_hdr(buyer["access_token"]), json={}).json()
    eid = esc["id"]

    # Unauthorized & invalid funding checks
    assert client.post(f"/api/escrow/{eid}/fund", headers=_hdr(outsider["access_token"]), json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "k-out"}).status_code == 403
    assert client.post(f"/api/escrow/{eid}/fund", headers=_hdr(art["access_token"]), json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "k-art"}).status_code == 403
    assert client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buyer["access_token"]), json={"expected_amount_paise": 3500000, "buyer_confirmed": False, "idempotency_key": "k-noconf"}).status_code == 409
    assert client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buyer["access_token"]), json={"expected_amount_paise": 3000000, "buyer_confirmed": True, "idempotency_key": "k-badamt"}).status_code == 422

    # Valid funding
    funded = client.post(
        f"/api/escrow/{eid}/fund",
        headers=_hdr(buyer["access_token"]),
        json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "k-fund-1"},
    )
    assert funded.status_code == 200
    assert funded.json()["status"] == "FUNDED"
    assert funded.json()["remaining_balance_paise"] == 3500000
    assert [m["status"] for m in funded.json()["milestones"]] == ["AVAILABLE", "LOCKED", "LOCKED"]

    # Idempotent replay succeeds; duplicate different key fails
    replay = client.post(
        f"/api/escrow/{eid}/fund",
        headers=_hdr(buyer["access_token"]),
        json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "k-fund-1"},
    )
    assert replay.status_code == 200
    assert replay.json()["total_funded_paise"] == 3500000
    assert client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buyer["access_token"]), json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "k-fund-other"}).status_code == 409

    # Skipping M1 -> M2 fails; releasing M1 without evidence fails
    m1, m2 = funded.json()["milestones"][0], funded.json()["milestones"][1]
    assert client.post(f"/api/escrow/{eid}/milestones/{m2['id']}/request-approval", headers=_hdr(art["access_token"])).status_code == 409
    assert client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/request-approval", headers=_hdr(art["access_token"])).status_code == 409

    # Upload evidence, test rejection & resubmission
    ev1 = client.post(
        f"/api/escrow/{eid}/milestones/{m1['id']}/evidence",
        headers=_hdr(art["access_token"]),
        data={"evidence_type": "raw_material_photo", "description": "Blurry initial receipt"},
        files={"file": ("yarn1.png", _textured_png(seed=101), "image/png")},
    )
    assert ev1.status_code == 201
    # Artisan CANNOT review own milestone evidence
    assert client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/review", headers=_hdr(art["access_token"]), json={"approved": True, "comments": "self"}).status_code == 403

    rej_rev = client.post(
        f"/api/escrow/{eid}/milestones/{m1['id']}/review",
        headers=_hdr(buyer["access_token"]),
        json={"approved": False, "comments": "Need clearer invoice date"},
    )
    assert rej_rev.status_code == 200
    assert rej_rev.json()["status"] == "REJECTED"

    # Resubmit after rejection
    ev2 = client.post(
        f"/api/escrow/{eid}/milestones/{m1['id']}/evidence",
        headers=_hdr(art["access_token"]),
        data={"evidence_type": "raw_material_photo", "description": "Clear silk yarn invoice"},
        files={"file": ("yarn2.png", _textured_png(seed=102), "image/png")},
    )
    assert ev2.status_code == 201
    assert client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/submit", headers=_hdr(art["access_token"]), json={"note": "Resubmitted"}).status_code == 200
    assert client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/review", headers=_hdr(buyer["access_token"]), json={"approved": True, "comments": "Verified"}).status_code == 200

    # Request approval -> artisan cannot approve/release; expired approval cannot release
    app1 = client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/request-approval", headers=_hdr(art["access_token"]))
    assert app1.status_code == 201
    app1_id = app1.json()["approval_id"]
    assert app1.json()["approving_user_id"] == buyer["user"]["id"]
    assert client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/release", headers=_hdr(art["access_token"]), json={"idempotency_key": "art-steal"}).status_code == 403

    with SessionLocal() as db:
        ar = db.get(ApprovalRequest, app1_id)
        ar.expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
        db.commit()
    assert client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/release", headers=_hdr(buyer["access_token"]), json={"idempotency_key": "exp-rel"}).status_code in (409, 410)

    # Fresh non-expired approval succeeds & concurrent second key rejected
    app2 = client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/request-approval", headers=_hdr(art["access_token"])).json()
    assert app2["approval_id"] != app1_id

    def _do_release(key: str):
        return client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/release", headers=_hdr(buyer["access_token"]), json={"idempotency_key": key})

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_do_release, "rel-m1-ok")
        f2 = pool.submit(_do_release, "rel-m1-dup")
        r1, r2 = f1.result(), f2.result()

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses in ([200, 409], [200, 403], [200, 200])
    # Re-fetch escrow; M1 released once cleanly
    after_m1 = client.get(f"/api/escrow/{eid}", headers=_hdr(buyer["access_token"])).json()
    assert after_m1["total_released_artisan_paise"] == 997500
    assert after_m1["remaining_balance_paise"] == 2502500
    assert after_m1["milestones"][1]["status"] == "AVAILABLE"


def test_full_sambalpuri_lifecycle_commission_delivery_earnings_and_simulated_buyer(p5_env):
    client, SessionLocal, _settings = p5_env
    art = _reg(client, "full_art@weaveid.in", role="artisan")
    buyer = _reg(client, "full_buy@weaveid.in", role="buyer")
    _pid, fp_id, oid = _setup_published_product_and_order(
        client, art["access_token"], buyer["access_token"], unit_price_paise=3500000, confirm_order=True
    )
    esc = client.post(f"/api/orders/{oid}/escrow", headers=_hdr(buyer["access_token"]), json={}).json()
    eid = esc["id"]
    client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buyer["access_token"]), json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "full-fund"})
    m1, m2, m3 = esc["milestones"]

    for seq, m, key in [(1, m1, "rel-m1"), (2, m2, "rel-m2")]:
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/evidence", headers=_hdr(art["access_token"]), data={"evidence_type": m["required_evidence_type"], "description": f"M{seq} ok"})
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/request-approval", headers=_hdr(art["access_token"]))
        assert client.post(f"/api/escrow/{eid}/milestones/{m['id']}/release", headers=_hdr(buyer["access_token"]), json={"idempotency_key": key}).status_code == 200

    # Dispatch -> fingerprint locked; cannot swap to another fingerprint
    disp = client.post(
        f"/api/orders/{oid}/dispatch",
        headers=_hdr(art["access_token"]),
        json={"shipping_reference": "AWB-100", "courier_name": "India Post", "fingerprint_id": fp_id},
    )
    assert disp.status_code == 200
    assert disp.json()["fingerprint_locked"] is True

    # Confirm receipt + verify fabric + accept
    assert client.post(f"/api/orders/{oid}/delivery/confirm-receipt", headers=_hdr(buyer["access_token"])).status_code == 200
    ver = client.post(
        f"/api/orders/{oid}/delivery/verify",
        headers=_hdr(buyer["access_token"]),
        files={"file": ("delivery.png", _textured_png(seed=101, brightness=1.04, crop_shift=True), "image/png")},
    )
    assert ver.status_code == 200
    vj = ver.json()
    manual = vj["outcome"] != "MATCH"
    assert client.post(
        f"/api/orders/{oid}/delivery/accept",
        headers=_hdr(buyer["access_token"]),
        json={"manual_review_approved": manual, "manual_review_note": "Confirmed" if manual else ""},
    ).status_code == 200

    # Final milestone release -> releases commission + completes order + converts reserved->sold inventory
    client.post(f"/api/escrow/{eid}/milestones/{m3['id']}/evidence", headers=_hdr(art["access_token"]), data={"evidence_type": m3["required_evidence_type"], "description": "Delivered"})
    client.post(f"/api/escrow/{eid}/milestones/{m3['id']}/request-approval", headers=_hdr(art["access_token"]))
    done = client.post(f"/api/escrow/{eid}/milestones/{m3['id']}/release", headers=_hdr(buyer["access_token"]), json={"idempotency_key": "rel-m3"})
    assert done.status_code == 200
    dj = done.json()
    assert dj["status"] == "COMPLETED"
    assert dj["total_released_artisan_paise"] == 3325000
    assert dj["total_commission_released_paise"] == 175000
    assert dj["remaining_balance_paise"] == 0

    recon = client.get(f"/api/escrow/{eid}/reconciliation", headers=_hdr(buyer["access_token"])).json()
    assert recon["is_balanced"] is True
    assert recon["accounted_total_paise"] == 3500000

    integ = client.get(f"/api/escrow/{eid}/integrity", headers=_hdr(buyer["access_token"])).json()
    assert integ["is_valid"] is True
    assert integ["event_count"] >= 9

    earnings = client.get("/api/artisans/me/earnings", headers=_hdr(art["access_token"])).json()
    assert earnings["total_released_paise"] == 3325000
    assert earnings["total_commission_paise"] == 175000

    btx = client.get("/api/buyers/me/transactions", headers=_hdr(buyer["access_token"])).json()
    assert btx["total_funded_paise"] == 3500000
    assert btx["total_released_artisan_paise"] == 3325000

    with SessionLocal() as db:
        inv = db.query(ProductInventory).filter(ProductInventory.product_id == _pid).one()
        assert inv.reserved_stock == 0
        assert inv.sold_stock == 1
        ord_row = db.get(Order, oid)
        assert ord_row.status == "COMPLETED"

    # Simulated buyer (WB004) milestone approval NEVER assigns approver to artisan
    _aid, _admin_tok = _create_admin_token(client, SessionLocal)
    wb004 = next(b for b in client.get("/api/buyers/simulated", headers=_hdr(art["access_token"])).json() if b["external_buyer_code"] == "WB004")
    _sp, _sfp, sim_oid = _setup_published_product_and_order(
        client, art["access_token"], simulated_buyer_id=wb004["id"], unit_price_paise=1000000, confirm_order=True
    )
    sim_esc = client.post(f"/api/orders/{sim_oid}/escrow", headers=_hdr(art["access_token"]), json={}).json()
    client.post(f"/api/escrow/{sim_esc['id']}/fund", headers=_hdr(_admin_tok), json={"expected_amount_paise": 1000000, "buyer_confirmed": True, "idempotency_key": "sim-fund"})
    sm1 = sim_esc["milestones"][0]
    client.post(f"/api/escrow/{sim_esc['id']}/milestones/{sm1['id']}/evidence", headers=_hdr(art["access_token"]), data={"evidence_type": sm1["required_evidence_type"], "description": "Sim yarn"})
    sim_app = client.post(f"/api/escrow/{sim_esc['id']}/milestones/{sm1['id']}/request-approval", headers=_hdr(art["access_token"])).json()
    assert sim_app["approving_user_id"] != art["user"]["id"]


def test_delivery_fingerprint_blocking_outcomes(p5_env):
    client, _Session, _settings = p5_env
    art = _reg(client, "deliv_art@weaveid.in", role="artisan")
    buyer = _reg(client, "deliv_buy@weaveid.in", role="buyer")
    _pid, fp_id, oid = _setup_published_product_and_order(
        client, art["access_token"], buyer["access_token"], unit_price_paise=1000000, confirm_order=True
    )
    esc = client.post(f"/api/orders/{oid}/escrow", headers=_hdr(buyer["access_token"]), json={}).json()
    eid = esc["id"]
    client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buyer["access_token"]), json={"expected_amount_paise": 1000000, "buyer_confirmed": True, "idempotency_key": "dfund"})
    for m, k in zip(esc["milestones"][:2], ["dm1", "dm2"]):
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/evidence", headers=_hdr(art["access_token"]), data={"evidence_type": m["required_evidence_type"], "description": "ok"})
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/request-approval", headers=_hdr(art["access_token"]))
        client.post(f"/api/escrow/{eid}/milestones/{m['id']}/release", headers=_hdr(buyer["access_token"]), json={"idempotency_key": k})

    client.post(f"/api/orders/{oid}/dispatch", headers=_hdr(art["access_token"]), json={"shipping_reference": "AWB-D1", "courier_name": "Courier", "fingerprint_id": fp_id})
    client.post(f"/api/orders/{oid}/delivery/confirm-receipt", headers=_hdr(buyer["access_token"]))

    # 1. Exact duplicate byte photo -> POSSIBLE_REUSED_IMAGE blocks acceptance without manual override
    reused = client.post(f"/api/orders/{oid}/delivery/verify", headers=_hdr(buyer["access_token"]), files={"file": ("dup.png", _textured_png(seed=101), "image/png")}).json()
    assert reused["outcome"] == "POSSIBLE_REUSED_IMAGE"
    assert client.post(f"/api/orders/{oid}/delivery/accept", headers=_hdr(buyer["access_token"]), json={"manual_review_approved": False}).status_code == 409

    # 2. Different fabric pattern -> MISMATCH / UNCERTAIN blocks final payment approval until manual review
    diff = client.post(f"/api/orders/{oid}/delivery/verify", headers=_hdr(buyer["access_token"]), files={"file": ("diff.png", _textured_png(seed=999, blur=True), "image/png")}).json()
    assert diff["outcome"] in ("MISMATCH", "UNCERTAIN", "INSUFFICIENT_IMAGE_QUALITY")
    assert client.post(f"/api/orders/{oid}/delivery/accept", headers=_hdr(buyer["access_token"]), json={"manual_review_approved": False}).status_code == 409


def test_dispute_freeze_resolution_refund_and_ledger_append_only_integrity(p5_env):
    client, SessionLocal, _settings = p5_env
    _aid, admin_tok = _create_admin_token(client, SessionLocal)
    art = _reg(client, "disp_art@weaveid.in", role="artisan")
    buyer = _reg(client, "disp_buy@weaveid.in", role="buyer")
    _pid, _fp_id, oid = _setup_published_product_and_order(
        client, art["access_token"], buyer["access_token"], unit_price_paise=2000000, confirm_order=True
    )
    esc = client.post(f"/api/orders/{oid}/escrow", headers=_hdr(buyer["access_token"]), json={}).json()
    eid = esc["id"]
    client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buyer["access_token"]), json={"expected_amount_paise": 2000000, "buyer_confirmed": True, "idempotency_key": "disp-fund"})

    # Release M1 (570,000), leaving 1,430,000
    m1, m2 = esc["milestones"][0], esc["milestones"][1]
    client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/evidence", headers=_hdr(art["access_token"]), data={"evidence_type": m1["required_evidence_type"], "description": "Yarn"})
    client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/request-approval", headers=_hdr(art["access_token"]))
    client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/release", headers=_hdr(buyer["access_token"]), json={"idempotency_key": "disp-m1"})

    # Raise dispute -> freezes M2/M3, creates notifications
    disp = client.post(f"/api/orders/{oid}/disputes", headers=_hdr(buyer["access_token"]), json={"reason": "Shade mismatch", "description": "Loom sample differs from agreed swatch"})
    assert disp.status_code == 201
    did = disp.json()["id"]
    assert client.get(f"/api/escrow/{eid}", headers=_hdr(buyer["access_token"])).json()["status"] == "DISPUTED"
    assert client.post(f"/api/escrow/{eid}/milestones/{m2['id']}/evidence", headers=_hdr(art["access_token"]), data={"evidence_type": "weaving_progress_photo", "description": "blocked"}).status_code == 409

    # Non-admin cannot resolve
    assert client.post(f"/api/disputes/{did}/resolve", headers=_hdr(buyer["access_token"]), json={"outcome": "REFUND_UNRELEASED", "notes": "no"}).status_code == 403

    # Admin resolves with PARTIAL_ALLOCATION: release 300,000 to artisan, 100,000 commission, refund 1,030,000 to buyer = 1,430,000
    res = client.post(
        f"/api/disputes/{did}/resolve",
        headers=_hdr(admin_tok),
        json={
            "outcome": "PARTIAL_ALLOCATION",
            "notes": "Compensate partial weaving labor and refund remainder",
            "release_to_artisan_paise": 300000,
            "commission_paise": 100000,
            "refund_to_buyer_paise": 1030000,
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "CLOSED"

    recon = client.get(f"/api/escrow/{eid}/reconciliation", headers=_hdr(admin_tok)).json()
    assert recon["is_balanced"] is True
    assert recon["total_released_artisan_paise"] == 870000
    assert recon["total_commission_released_paise"] == 100000
    assert recon["total_refunded_paise"] == 1030000
    assert recon["remaining_balance_paise"] == 0

    # Verify notifications & SQLite append-only ledger triggers + hash-chain tamper detection
    with SessionLocal() as db:
        assert db.query(LocalNotification).filter(LocalNotification.related_escrow_id == eid).count() >= 2
        ev = db.query(TransactionEvent).filter(TransactionEvent.escrow_account_id == eid).order_by(TransactionEvent.event_sequence.asc()).first()
        assert ev is not None

        # Append-only trigger prevents SQL UPDATE and DELETE
        with pytest.raises(Exception):
            db.execute(text("UPDATE transaction_events SET amount_paise = 999 WHERE id = :id"), {"id": ev.id})
            db.commit()
        db.rollback()

        with pytest.raises(Exception):
            db.execute(text("DELETE FROM transaction_events WHERE id = :id"), {"id": ev.id})
            db.commit()
        db.rollback()

        # Re-read detached events & test tamper detection in verify_events_chain
        events = db.query(TransactionEvent).filter(TransactionEvent.escrow_account_id == eid).order_by(TransactionEvent.event_sequence.asc()).all()
        assert verify_events_chain(events)["is_valid"] is True
        events[0].current_event_hash = "deadbeef" * 8
        tamper_res = verify_events_chain(events)
        assert tamper_res["is_valid"] is False
        assert len(tamper_res["mismatches"]) >= 1

        esc_row = db.get(EscrowAccount, eid)
        assert reconcile_escrow_account(db, esc_row)["is_balanced"] is True


def test_ai_escrow_context_and_voice_financial_query(p5_env):
    client, _Session, _settings = p5_env
    art = _reg(client, "ai_art@weaveid.in", role="artisan")
    buyer = _reg(client, "ai_buy@weaveid.in", role="buyer")
    outsider = _reg(client, "ai_out@weaveid.in", role="buyer")
    _pid, _fp_id, oid = _setup_published_product_and_order(
        client, art["access_token"], buyer["access_token"], unit_price_paise=3500000, confirm_order=True
    )
    esc = client.post(f"/api/orders/{oid}/escrow", headers=_hdr(buyer["access_token"]), json={}).json()
    eid = esc["id"]
    client.post(f"/api/escrow/{eid}/fund", headers=_hdr(buyer["access_token"]), json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "ai-f1"})

    # Core Agent chat injects sanitized escrow snapshot without leaking floor/cost
    chat_res = client.post(
        "/api/chat",
        headers=_hdr(art["access_token"]),
        json={"message": "How much is held in escrow?", "order_id": oid, "escrow_id": eid},
    )
    assert chat_res.status_code == 200
    assert "35000.0" in chat_res.json()["reply"]
    assert "minimum_acceptable_price_paise" not in chat_res.json()["reply"]

    # Voice Financial Query endpoint checks DB + participant auth
    assert (
        client.post(
            "/api/chat/voice-financial-query",
            headers=_hdr(outsider["access_token"]),
            json={"escrow_id": eid, "question": "What is held?"},
        ).status_code
        == 403
    )

    vqa = client.post(
        "/api/chat/voice-financial-query",
        headers=_hdr(art["access_token"]),
        json={"escrow_id": eid, "question": "Mere escrow mein kitna paisa hai?", "language": "hi"},
    )
    assert vqa.status_code == 200
    vj = vqa.json()
    assert vj["escrow_id"] == eid
    assert vj["financial_summary"]["remaining_balance_inr"] == 35000.0
    assert vj["financial_summary"]["artisan_entitlement_inr"] == 33250.0
    assert vj["ai_used"] is True
