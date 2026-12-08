"""Phase 7 comprehensive full-stack backend, financial, CV, and security regression tests."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageFilter

from app.config import Settings
from app.models.ai_approval import ApprovalRequest


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def _reg(client, email: str, role: str, name: str) -> dict:
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name, "role": role, "state": "Odisha"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def _find_distinct_dataset_images() -> tuple[Path, Path]:
    gcn = sorted((Path(__file__).resolve().parents[2] / "datasets" / "HandloomGCN" / "Our_Handloom_Dataset").rglob("*.jpg"))
    nl = sorted((Path(__file__).resolve().parents[2] / "datasets" / "Neural-Loom" / "saree body").rglob("*.jpg"))
    img_a = next((p for p in gcn if 30_000 < p.stat().st_size < 2_000_000), None)
    img_b = next((p for p in nl if 30_000 < p.stat().st_size < 2_000_000), None)
    assert img_a is not None and img_b is not None
    return img_a, img_b


def _make_overlap_crop_bytes(src: Path) -> bytes:
    """Simulate a fresh overlapping photo (92% crop + slight brightness tweak) so SHA-256 differs while weave matches."""
    with Image.open(src) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        crop = rgb.crop((int(w * 0.04), int(h * 0.04), int(w * 0.96), int(h * 0.96))).resize((w, h))
        arr = np.clip(np.asarray(crop, dtype=np.int16) + 2, 0, 255).astype(np.uint8)
        out = io.BytesIO()
        Image.fromarray(arr, mode="RGB").save(out, format="JPEG", quality=92)
        return out.getvalue()


def _make_blurry_tiny_bytes() -> bytes:
    arr = np.full((120, 120, 3), 25, dtype=np.uint8)
    im = Image.fromarray(arr, mode="RGB").filter(ImageFilter.GaussianBlur(radius=4))
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=70)
    return out.getvalue()


@pytest.fixture()
def p7_env(test_db_and_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    client, SessionLocal, test_settings = test_db_and_client
    storage_dir = (tmp_path / "storage").resolve()
    for sub in ("product_images", "fingerprints", "verification_images", "escrow_evidence"):
        (storage_dir / sub).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Settings, "storage_dir", property(lambda self: storage_dir))
    return client, SessionLocal, test_settings, storage_dir


def test_demo_order_10_sarees_financials_approvals_disputes_and_security(p7_env):
    client, SessionLocal, _settings, _storage_dir = p7_env
    seller = _reg(client, "p7_seller@weaveid.in", "artisan", "P7 Weaver")
    buyer = _reg(client, "p7_buyer@weaveid.in", "buyer", "P7 Buyer")
    intruder = _reg(client, "p7_intruder@weaveid.in", "buyer", "P7 Intruder")

    s_hdr = _hdr(seller["access_token"])
    b_hdr = _hdr(buyer["access_token"])
    i_hdr = _hdr(intruder["access_token"])

    # Create & publish 10-saree listing @ INR 3,500
    prod = client.post(
        "/api/products",
        headers=s_hdr,
        json={
            "name": "P7 Sambalpuri Saree",
            "clothing_category": "Saree",
            "fabric_material": "Cotton",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "production_cost_paise": 220000,
            "asking_price_paise": 350000,
            "minimum_acceptable_price_paise": 310000,
            "max_discount_pct": "10.00",
            "available_stock": 10,
        },
    ).json()
    pid = prod["id"]
    card = client.post(
        "/api/chat/voice-proposal",
        headers=s_hdr,
        json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 10, "unit_price_paise": 350000},
    ).json()
    assert client.post(f"/api/approvals/{card['approval_id']}/approve", headers=s_hdr, json={"reason": "ok"}).status_code == 200

    # Security: buyer must NEVER receive owner pricing fields
    b_prod = client.get(f"/api/products/{pid}", headers=b_hdr).json()
    for secret_field in ("production_cost_paise", "minimum_acceptable_price_paise", "max_discount_pct"):
        assert secret_field not in b_prod

    # Security: unsafe upload (.exe) rejected cleanly
    bad_up = client.post(
        f"/api/products/{pid}/images",
        headers=s_hdr,
        files={"file": ("malware.exe", b"MZ\x90\x00not_image", "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # Negotiate & confirm order (10 x 3500 = 35,000)
    neg = client.post("/api/negotiations", headers=b_hdr, json={"product_id": pid, "requested_quantity": 10, "initial_offer_paise": 350000}).json()
    acc = client.post(f"/api/negotiations/{neg['id']}/request-acceptance", headers=s_hdr, json={"note": "agree"}).json()
    assert client.post(f"/api/approvals/{acc['approval_id']}/approve", headers=s_hdr, json={"reason": "ok"}).status_code == 200

    ord_data = client.post(
        "/api/orders",
        headers=b_hdr,
        json={"product_id": pid, "negotiation_id": neg["id"], "quantity": 10, "unit_price_paise": 350000},
    ).json()
    oid = ord_data["id"]
    assert ord_data["total_value_paise"] == 3_500_000
    assert ord_data["commission_amount_paise"] == 175_000
    assert ord_data["estimated_net_receipt_paise"] == 3_325_000

    conf = client.post(f"/api/orders/{oid}/request-confirmation", headers=s_hdr).json()
    assert client.post(f"/api/approvals/{conf['approval_id']}/approve", headers=s_hdr, json={"reason": "ok"}).status_code == 200

    # Create & fund escrow idempotently
    esc = client.post(f"/api/orders/{oid}/escrow", headers=b_hdr, json={}).json()
    eid = esc["id"]
    assert esc["total_order_amount_paise"] == 3_500_000
    assert esc["platform_commission_paise"] == 175_000
    assert esc["artisan_entitlement_paise"] == 3_325_000

    funded = client.post(
        f"/api/escrow/{eid}/fund",
        headers=b_hdr,
        json={"expected_amount_paise": 3_500_000, "buyer_confirmed": True, "idempotency_key": "p7-fund-1"},
    ).json()
    assert funded["status"] == "FUNDED"
    # Duplicate idempotent funding returns same balance without double counting
    dup_fund = client.post(
        f"/api/escrow/{eid}/fund",
        headers=b_hdr,
        json={"expected_amount_paise": 3_500_000, "buyer_confirmed": True, "idempotency_key": "p7-fund-1"},
    )
    assert dup_fund.status_code == 200
    assert dup_fund.json()["total_funded_paise"] == 3_500_000

    # Security IDOR check: intruder blocked from order/escrow/negotiations
    assert client.get(f"/api/orders/{oid}", headers=i_hdr).status_code == 403
    assert client.get(f"/api/escrow/{eid}", headers=i_hdr).status_code == 403
    assert client.get(f"/api/negotiations/{neg['id']}", headers=i_hdr).status_code == 403

    # Milestone 1 upload -> unauthorized seller release rejected -> buyer approves & releases -> duplicate release safe
    m1 = funded["milestones"][0]
    client.post(
        f"/api/escrow/{eid}/milestones/{m1['id']}/evidence",
        headers=s_hdr,
        data={"evidence_type": m1["required_evidence_type"], "description": "Yarn invoice attached"},
    )
    m1_card = client.post(f"/api/escrow/{eid}/milestones/{m1['id']}/request-approval", headers=s_hdr, json={}).json()
    # Seller cannot approve/release buyer-controlled payout!
    assert (
        client.post(
            f"/api/escrow/{eid}/milestones/{m1['id']}/release",
            headers=s_hdr,
            json={"idempotency_key": "bad-self-release"},
        ).status_code
        == 403
    )

    # Test expired approval card cannot be approved cleanly
    with SessionLocal() as db:
        exp_req = db.get(ApprovalRequest, m1_card["approval_id"])
        assert exp_req is not None
        exp_req.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()
    exp_resp = client.post(
        f"/api/escrow/{eid}/milestones/{m1['id']}/release",
        headers=b_hdr,
        json={"idempotency_key": "expired-try"},
    )
    assert exp_resp.status_code in (409, 410)

    # Re-create fresh approval & approve cleanly
    with SessionLocal() as db:
        exp_req = db.get(ApprovalRequest, m1_card["approval_id"])
        assert exp_req is not None
        exp_req.expires_at = datetime.now(timezone.utc) + timedelta(hours=12)
        exp_req.status = "PENDING_APPROVAL"
        db.commit()

    rel1 = client.post(
        f"/api/escrow/{eid}/milestones/{m1['id']}/release",
        headers=b_hdr,
        json={"idempotency_key": "p7-rel-m1"},
    )
    assert rel1.status_code == 200
    assert rel1.json()["total_released_artisan_paise"] == m1["amount_paise"]
    # Duplicate release idempotency key does NOT double-credit
    rel1_dup = client.post(
        f"/api/escrow/{eid}/milestones/{m1['id']}/release",
        headers=b_hdr,
        json={"idempotency_key": "p7-rel-m1"},
    )
    assert rel1_dup.status_code == 200
    assert rel1_dup.json()["total_released_artisan_paise"] == m1["amount_paise"]

    # Register fingerprint & test CV verification outcomes + never auto-release final payment
    img_a, img_b = _find_distinct_dataset_images()
    with img_a.open("rb") as fh:
        fp = client.post(
            "/api/fingerprints/register",
            headers=s_hdr,
            data={"product_id": str(pid), "piece_code": "P7-SWATCH-1", "region_label": "pallu_border"},
            files={"file": (img_a.name, fh, "image/jpeg")},
        )
    assert fp.status_code == 201
    fid = fp.json()["fingerprint_id"]

    # Dispatch with locked fingerprint
    disp = client.post(
        f"/api/orders/{oid}/dispatch",
        headers=s_hdr,
        json={"shipping_reference": "IND-P7-001", "courier_name": "India Post", "fingerprint_id": fid},
    )
    assert disp.status_code == 200

    # Buyer confirms receipt before delivery verification
    rcpt = client.post(f"/api/orders/{oid}/delivery/confirm-receipt", headers=b_hdr)
    assert rcpt.status_code == 200

    # Same-image duplicate detection
    with img_a.open("rb") as fh:
        dup_v = client.post(
            f"/api/fingerprints/{fid}/verify",
            headers=b_hdr,
            files={"file": (img_a.name, fh, "image/jpeg")},
        ).json()
    assert dup_v["exact_duplicate"] is True
    assert dup_v["verification_status"] == "POSSIBLE_REUSED_IMAGE"

    # Overlapping crop -> MATCH or UNCERTAIN (and never releases escrow on its own!)
    overlap = _make_overlap_crop_bytes(img_a)
    ov_res = client.post(
        f"/api/orders/{oid}/delivery/verify",
        headers=b_hdr,
        files={"file": ("overlap.jpg", overlap, "image/jpeg")},
    )
    assert ov_res.status_code == 200, ov_res.text
    ov_v = ov_res.json()
    assert ov_v["outcome"] in ("MATCH", "UNCERTAIN")

    # Different fabric -> MISMATCH
    with img_b.open("rb") as fh:
        diff_v = client.post(
            f"/api/fingerprints/{fid}/verify",
            headers=b_hdr,
            files={"file": (img_b.name, fh, "image/jpeg")},
        ).json()
    assert diff_v["verification_status"] == "MISMATCH"

    # Poor quality dark blurry -> INSUFFICIENT_IMAGE_QUALITY
    poor_v = client.post(
        f"/api/fingerprints/{fid}/verify",
        headers=b_hdr,
        files={"file": ("tiny_blur.jpg", _make_blurry_tiny_bytes(), "image/jpeg")},
    ).json()
    assert poor_v["verification_status"] == "INSUFFICIENT_IMAGE_QUALITY"

    # Escrow MUST NOT be completed merely because verification ran!
    esc_now = client.get(f"/api/escrow/{eid}", headers=b_hdr).json()
    assert esc_now["status"] != "COMPLETED"

    # Dispute freezes remaining balance cleanly
    d_res = client.post(
        f"/api/orders/{oid}/disputes",
        headers=b_hdr,
        json={"reason": "Mismatched sample", "description": "Freeze unreleased milestones pending check"},
    )
    assert d_res.status_code == 201
    esc_frozen = client.get(f"/api/escrow/{eid}", headers=b_hdr).json()
    assert esc_frozen["status"] == "DISPUTED"

    # Ledger integrity & reconciliation hold cleanly
    assert client.get(f"/api/escrow/{eid}/integrity", headers=b_hdr).json()["is_valid"] is True
    assert client.get(f"/api/escrow/{eid}/reconciliation", headers=b_hdr).json()["is_balanced"] is True
