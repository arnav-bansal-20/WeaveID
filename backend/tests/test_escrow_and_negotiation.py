"""Tests for the escrow state machine (full 8x8 matrix + end-to-end money conservation),
idempotency keys, webhook HMAC verification & replay protection, negotiation floor bounds,
append-only audit_log trigger, and Alembic migrations."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core import config as config_mod
from app.core.errors import Conflict, Forbidden
from app.models.enums import EscrowState
from app.services.escrow.state_machine import ALLOWED_TRANSITIONS, assert_transition_allowed
from app.services.payments import get_payment_provider, sign_mock_webhook
from tests.conftest import auth_headers, create_admin, make_image_bytes, register_and_login


def test_exhaustive_escrow_transition_matrix():
    for src in EscrowState:
        for dst in EscrowState:
            allowed_roles = ALLOWED_TRANSITIONS.get((src, dst))
            if allowed_roles is None:
                for role in ("buyer", "weaver", "admin", "system"):
                    with pytest.raises(Conflict):
                        assert_transition_allowed(src, dst, role)
            else:
                for role in ("buyer", "weaver", "admin", "system"):
                    if role in allowed_roles:
                        assert_transition_allowed(src, dst, role)
                    else:
                        with pytest.raises(Forbidden):
                            assert_transition_allowed(src, dst, role)


def _setup_published_listing(
    client: TestClient, wh: dict[str, str], *, price: int = 1_000_000, floor: int = 880_000, bps: int = 1500
):
    lid = client.post(
        "/api/v1/listings",
        headers=wh,
        json={
            "title": "Kanchipuram Korvai Silk Saree",
            "material": "Mulberry Silk",
            "weave_type": "Korvai",
            "price_paise": price,
            "price_floor_paise": floor,
            "max_discount_bps": bps,
        },
    ).json()["id"]
    client.post(f"/api/v1/listings/{lid}/approve", headers=wh)
    client.post(f"/api/v1/listings/{lid}/publish", headers=wh)
    return lid


def test_full_commission_escrow_lifecycle_idempotency_and_immutable_audit_log(client: TestClient, db: Session):
    weaver = register_and_login(client, "w_esc@test.example", "weaver")
    buyer = register_and_login(client, "b_esc@test.example", "buyer")
    admin = create_admin(db, client, "adm_esc@test.example")
    wh = auth_headers(weaver["access"])
    bh = auth_headers(buyer["access"])

    lid = _setup_published_listing(client, wh, price=1_000_000, floor=900_000)

    # Missing Idempotency-Key -> 400
    assert client.post("/api/v1/commissions", headers=bh, json={"listing_id": lid}).status_code == 400

    # Create commission (CREATED)
    c_resp = client.post(
        "/api/v1/commissions", headers=auth_headers(buyer["access"], "idem-c-0001"), json={"listing_id": lid}
    )
    assert c_resp.status_code == 201
    cid = c_resp.json()["id"]
    assert c_resp.json()["state"] == "CREATED"
    assert c_resp.json()["yarn_tranche_paise"] == 300_000
    assert c_resp.json()["final_tranche_paise"] == 700_000

    # Illegal skip: cannot release-yarn or release-final before funding!
    skip1 = client.post(
        f"/api/v1/commissions/{cid}/release-yarn", headers=auth_headers(buyer["access"], "idem-skip-1")
    )
    assert skip1.status_code == 409
    skip2 = client.post(
        f"/api/v1/commissions/{cid}/release-final", headers=auth_headers(buyer["access"], "idem-skip-2")
    )
    assert skip2.status_code == 409

    # CREATED -> FUNDED
    funded = client.post(f"/api/v1/commissions/{cid}/fund", headers=auth_headers(buyer["access"], "idem-fund-01"))
    assert funded.status_code == 200
    assert funded.json()["state"] == "FUNDED"
    assert funded.json()["funded_paise"] == 1_000_000

    # Repeating the EXACT same Idempotency-Key replays the 200 without failing or double-charging!
    replayed = client.post(f"/api/v1/commissions/{cid}/fund", headers=auth_headers(buyer["access"], "idem-fund-01"))
    assert replayed.status_code == 200
    assert replayed.headers.get("Idempotency-Replayed") == "true"

    # Reusing the same Idempotency-Key on a DIFFERENT endpoint/payload is rejected (422)!
    mismatch = client.post(
        f"/api/v1/commissions/{cid}/release-yarn", headers=auth_headers(buyer["access"], "idem-fund-01")
    )
    assert mismatch.status_code == 422

    # A NEW Idempotency-Key trying to fund an already-FUNDED commission is rejected by state machine (409)!
    fund_again = client.post(
        f"/api/v1/commissions/{cid}/fund", headers=auth_headers(buyer["access"], "idem-fund-02")
    )
    assert fund_again.status_code == 409

    # FUNDED -> YARN_RELEASED (30% = 300_000 released)
    yarn = client.post(
        f"/api/v1/commissions/{cid}/release-yarn", headers=auth_headers(buyer["access"], "idem-yarn-01")
    )
    assert yarn.status_code == 200
    assert yarn.json()["state"] == "YARN_RELEASED"
    assert yarn.json()["released_paise"] == 300_000
    # Second yarn release with a fresh key -> blocked by state machine (no double release!).
    assert (
        client.post(
            f"/api/v1/commissions/{cid}/release-yarn", headers=auth_headers(buyer["access"], "idem-yarn-02")
        ).status_code
        == 409
    )
    # Cancellation after yarn is already released is forbidden -> must open a dispute instead.
    assert (
        client.post(
            f"/api/v1/commissions/{cid}/cancel",
            headers=auth_headers(buyer["access"], "idem-late-cancel"),
            json={"reason": "changed mind"},
        ).status_code
        == 409
    )

    # YARN_RELEASED -> PROGRESS_SUBMITTED (weaver uploads 50% progress photo & registers finished cloth fingerprint)
    prog_img = client.post(
        "/api/v1/images",
        headers=wh,
        data={"purpose": "progress"},
        files={"file": ("prog.png", make_image_bytes("PNG", color=(120, 90, 40)), "image/png")},
    ).json()["id"]
    prog = client.post(f"/api/v1/commissions/{cid}/progress", headers=wh, json={"progress_image_id": prog_img})
    assert prog.status_code == 200 and prog.json()["state"] == "PROGRESS_SUBMITTED"

    # Buyer of this commission IS permitted to view the weaver's progress photo URL.
    assert client.get(f"/api/v1/images/{prog_img}/url", headers=bh).status_code == 200

    fp_bytes = make_image_bytes("PNG", color=(200, 50, 70))
    fp_img = client.post(
        "/api/v1/images", headers=wh, data={"purpose": "fingerprint"}, files={"file": ("fp.png", fp_bytes, "image/png")}
    ).json()["id"]
    fp_id = client.post("/api/v1/fingerprints", headers=wh, json={"image_id": fp_img}).json()["id"]
    att = client.post(f"/api/v1/commissions/{cid}/attach-fingerprint", headers=wh, json={"fingerprint_id": fp_id})
    assert att.status_code == 200

    # Buyer tries verifying delivery with a WRONG saree photo -> rejected 422, stays PROGRESS_SUBMITTED!
    wrong_deliv = client.post(
        "/api/v1/images",
        headers=bh,
        data={"purpose": "delivery"},
        files={"file": ("wrong.png", make_image_bytes("PNG", color=(10, 200, 30), checker=True), "image/png")},
    ).json()["id"]
    bad_ver = client.post(
        f"/api/v1/commissions/{cid}/verify-delivery",
        headers=auth_headers(buyer["access"], "idem-ver-bad"),
        json={"delivery_image_id": wrong_deliv},
    )
    assert bad_ver.status_code == 422
    assert client.get(f"/api/v1/commissions/{cid}", headers=bh).json()["state"] == "PROGRESS_SUBMITTED"

    # Buyer re-photographs matching patch -> PROGRESS_SUBMITTED -> DELIVERED_VERIFIED
    good_deliv = client.post(
        "/api/v1/images",
        headers=bh,
        data={"purpose": "delivery"},
        files={"file": ("good.jpg", make_image_bytes("JPEG", color=(200, 50, 70)), "image/jpeg")},
    ).json()["id"]
    good_ver = client.post(
        f"/api/v1/commissions/{cid}/verify-delivery",
        headers=auth_headers(buyer["access"], "idem-ver-good"),
        json={"delivery_image_id": good_deliv},
    )
    assert good_ver.status_code == 200
    assert good_ver.json()["state"] == "DELIVERED_VERIFIED"

    # DELIVERED_VERIFIED -> RELEASED (remaining 700_000 released; total released == 1_000_000)
    rel = client.post(
        f"/api/v1/commissions/{cid}/release-final", headers=auth_headers(buyer["access"], "idem-final-01")
    )
    assert rel.status_code == 200
    assert rel.json()["state"] == "RELEASED"
    assert rel.json()["released_paise"] == 1_000_000
    assert rel.json()["refunded_paise"] == 0

    # Second release-final with a fresh key -> blocked (409), preventing double payout.
    assert (
        client.post(
            f"/api/v1/commissions/{cid}/release-final", headers=auth_headers(buyer["access"], "idem-final-02")
        ).status_code
        == 409
    )

    # Admin audit log records every single transition in order.
    logs = client.get(
        "/api/v1/admin/audit-logs",
        params={"entity_type": "commission", "entity_id": cid},
        headers=auth_headers(admin["access"]),
    )
    assert logs.status_code == 200
    to_states = [row["to_state"] for row in reversed(logs.json()) if row["from_state"] != row["to_state"]]
    assert to_states == [
        "CREATED",
        "FUNDED",
        "YARN_RELEASED",
        "PROGRESS_SUBMITTED",
        "DELIVERED_VERIFIED",
        "RELEASED",
    ]

    # Database trigger rejects UPDATE and DELETE on audit_log!
    with pytest.raises((IntegrityError, OperationalError)):
        db.execute(text("DELETE FROM audit_log"))
        db.commit()
    db.rollback()
    with pytest.raises((IntegrityError, OperationalError)):
        db.execute(text("UPDATE audit_log SET action = 'tampered'"))
        db.commit()
    db.rollback()


def test_dispute_resolution_releases_or_refunds_only_unreleased_remainder(client: TestClient, db: Session):
    weaver = register_and_login(client, "w_disp@test.example", "weaver")
    buyer = register_and_login(client, "b_disp@test.example", "buyer")
    admin = create_admin(db, client, "adm_disp@test.example")
    wh = auth_headers(weaver["access"])

    lid = _setup_published_listing(client, wh, price=1_000_000, floor=900_000)
    cid = client.post(
        "/api/v1/commissions", headers=auth_headers(buyer["access"], "idem-dc-1"), json={"listing_id": lid}
    ).json()["id"]
    client.post(f"/api/v1/commissions/{cid}/fund", headers=auth_headers(buyer["access"], "idem-df-1"))
    client.post(f"/api/v1/commissions/{cid}/release-yarn", headers=auth_headers(buyer["access"], "idem-dy-1"))

    # Buyer opens dispute after yarn release (300_000 already paid to weaver; 700_000 still in escrow).
    disp = client.post(
        f"/api/v1/commissions/{cid}/dispute",
        headers=auth_headers(buyer["access"]),
        json={"reason": "weave delayed past agreed timeline"},
    )
    assert disp.status_code == 201
    assert disp.json()["commission"]["state"] == "DISPUTED"
    did = disp.json()["dispute"]["id"]

    # Admin resolves with refund -> ONLY the unreleased 700_000 is refunded (300_000 + 700_000 == 1_000_000).
    resolved = client.post(
        f"/api/v1/admin/disputes/{did}/resolve",
        headers=auth_headers(admin["access"], "idem-resolve-1"),
        json={"outcome": "resolved_refund", "resolution_note": "Refunded remaining 70% after mediation"},
    )
    assert resolved.status_code == 200
    comm_after = resolved.json()["commission"]
    assert comm_after["state"] == "CANCELLED"
    assert comm_after["released_paise"] == 300_000
    assert comm_after["refunded_paise"] == 700_000


def test_signed_payment_webhook_verification_and_replay_protection(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("WEAVEID_MOCK_PAYMENT_AUTO_CAPTURE", "false")
    config_mod.get_settings.cache_clear()
    get_payment_provider.cache_clear()

    weaver = register_and_login(client, "w_wh@test.example", "weaver")
    buyer = register_and_login(client, "b_wh@test.example", "buyer")
    lid = _setup_published_listing(client, auth_headers(weaver["access"]), price=500_000, floor=450_000)

    cid = client.post(
        "/api/v1/commissions", headers=auth_headers(buyer["access"], "idem-wh-c1"), json={"listing_id": lid}
    ).json()["id"]
    init = client.post(f"/api/v1/commissions/{cid}/fund", headers=auth_headers(buyer["access"], "idem-wh-f1"))
    assert init.json()["state"] == "CREATED"  # waiting for async webhook capture

    payload = json.dumps(
        {
            "event_id": "evt_0001",
            "event_type": "payment.captured",
            "commission_id": cid,
            "provider_ref": "mock_async_0001",
            "amount_paise": 500_000,
        }
    ).encode()
    secret = config_mod.get_settings().payment_webhook_secret.get_secret_value()

    # 1. Missing or bad signature -> 401
    assert client.post("/api/v1/webhooks/payments", content=payload).status_code == 401
    bad_sig_res = client.post(
        "/api/v1/webhooks/payments",
        content=payload,
        headers={"X-WeaveID-Signature": f"t={int(time.time())},v1=deadbeef"},
    )
    assert bad_sig_res.status_code == 401

    # 2. Stale timestamp outside tolerance -> 401
    stale_sig = sign_mock_webhook(payload, secret, timestamp=int(time.time()) - 3600)
    stale_res = client.post(
        "/api/v1/webhooks/payments", content=payload, headers={"X-WeaveID-Signature": stale_sig}
    )
    assert stale_res.status_code == 401

    # 3. Valid signature -> transitions CREATED -> FUNDED
    good_sig = sign_mock_webhook(payload, secret)
    ok = client.post("/api/v1/webhooks/payments", content=payload, headers={"X-WeaveID-Signature": good_sig})
    assert ok.status_code == 200 and ok.json()["commission_state"] == "FUNDED"

    # 4. Replaying exact same signed webhook is safely deduplicated.
    dup = client.post("/api/v1/webhooks/payments", content=payload, headers={"X-WeaveID-Signature": good_sig})
    assert dup.status_code == 200 and dup.json()["commission_state"] == "FUNDED"


def test_negotiation_enforces_floor_and_max_discount_without_leaking_floor(client: TestClient):
    weaver = register_and_login(client, "w_neg@test.example", "weaver")
    buyer = register_and_login(client, "b_neg@test.example", "buyer")
    wh = auth_headers(weaver["access"])
    bh = auth_headers(buyer["access"])

    # List price = 1_000_000; floor = 900_000; max_discount_bps = 800 (8% -> min 920_000).
    # Effective floor = max(900_000, 920_000) = 920_000.
    lid = _setup_published_listing(client, wh, price=1_000_000, floor=900_000, bps=800)

    # Below effective floor (910_000 < 920_000) -> 422, and secret floor numbers do NOT appear in error text!
    low = client.post("/api/v1/negotiations", headers=bh, json={"listing_id": lid, "offer_paise": 910_000})
    assert low.status_code == 422
    assert "900000" not in low.text and "920000" not in low.text

    # Above list price -> 422
    high = client.post("/api/v1/negotiations", headers=bh, json={"listing_id": lid, "offer_paise": 1_100_000})
    assert high.status_code == 422

    # Valid offer (930_000) -> weaver counters (960_000) -> weaver accepts -> creates Commission(CREATED) at 960_000!
    neg = client.post("/api/v1/negotiations", headers=bh, json={"listing_id": lid, "offer_paise": 930_000}).json()
    nid = neg["id"]
    counter = client.post(f"/api/v1/negotiations/{nid}/offers", headers=wh, json={"amount_paise": 960_000})
    assert counter.status_code == 201
    acc = client.post(f"/api/v1/negotiations/{nid}/accept", headers=wh)
    assert acc.status_code == 200
    assert acc.json()["commission"]["total_paise"] == 960_000
    assert acc.json()["commission"]["state"] == "CREATED"


def test_alembic_migrations_up_down_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    mig_db = f"sqlite:///{tmp_path / 'alembic_smoke.db'}"
    monkeypatch.setenv("WEAVEID_DATABASE_URL", mig_db)
    backend_dir = Path(__file__).resolve().parent.parent
    cfg = AlembicConfig(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
