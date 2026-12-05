"""Run Phase 5 Sambalpuri Ikat lifecycle & dispute resolution demonstrations and write reports/financial_reconciliation.json."""

from __future__ import annotations

import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings, get_settings  # noqa: E402
from app.database import Base  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.user import Role, User  # noqa: E402
from app.routers.fingerprints import get_fingerprint_engine  # noqa: E402
from app.security.password import hash_password  # noqa: E402
from app.services.fingerprint_service import FabricFingerprintEngine  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402


def _make_textured_swatch(seed: int = 42, variation: bool = False) -> bytes:
    """Create a deterministic high-texture woven swatch image suitable for SIFT/ORB/DINOv2 verification."""
    rng = np.random.default_rng(seed)
    h, w = 512, 512
    # Create woven grid + multi-frequency ikat motifs + natural yarn texture
    y, x = np.mgrid[0:h, 0:w]
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = 155 + 45 * np.sin(x * 0.08) * np.cos(y * 0.08) + 25 * np.sin((x + y) * 0.19)
    base[:, :, 1] = 65 + 40 * np.sin(y * 0.14) + 30 * np.cos(x * 0.23)
    base[:, :, 2] = 55 + 50 * np.cos((x - y) * 0.11) + 20 * np.sin(x * 0.31)
    # Add rich yarn slub noise + motif blocks
    noise = rng.normal(0, 14, size=(h, w, 3))
    arr = np.clip(base + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    if variation:
        # Slight camera brightness & subtle micro-shift without destroying local features
        img = ImageEnhance.Brightness(img).enhance(1.04)
        img = img.crop((4, 4, w - 4, h - 4)).resize((w, h), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp_path = Path(tmp).resolve()
        db_file = tmp_path / "phase5_demo.db"
        storage_dir = (tmp_path / "storage").resolve()
        storage_dir.mkdir(parents=True, exist_ok=True)

        settings = Settings(
            database_url=f"sqlite:///{db_file.as_posix()}",
            jwt_secret_key="phase5-demo-secret-key-for-local-script-only",
            lyzr_api_key="",
        )
        # Override computed directory properties safely for isolated run
        Settings.storage_dir = property(lambda self: storage_dir)  # type: ignore[method-assign]
        engine = create_engine(settings.database_url, connect_args={"check_same_thread": False}, future=True)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
        Base.metadata.create_all(bind=engine)

        # Seed roles & admin user
        with SessionLocal() as db:
            for rname in ("artisan", "buyer", "admin"):
                db.add(Role(name=rname))
            db.flush()
            admin_role = db.query(Role).filter(Role.name == "admin").one()
            db.add(
                User(
                    email="admin_demo@weaveid.in",
                    password_hash=hash_password("AdminDemo!123"),
                    full_name="WeaveID Platform Admin",
                    role_id=admin_role.id,
                    is_active=True,
                )
            )
            db.commit()

        from app.database import get_db

        def override_get_db():
            db = SessionLocal()
            try:
                yield db
            finally:
                db.close()

        fp_engine = FabricFingerprintEngine(settings=settings)
        app = create_app(settings_override=settings)
        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_fingerprint_engine] = lambda: fp_engine

        client = TestClient(app)

        # Helper to register + login
        def auth_user(email: str, password: str, role: str, name: str) -> dict[str, str]:
            r = client.post(
                "/api/auth/register",
                json={"email": email, "password": password, "role": role, "full_name": name},
            )
            assert r.status_code in (201, 409), r.text
            tok = client.post("/api/auth/login", json={"email": email, "password": password}).json()["access_token"]
            return {"Authorization": f"Bearer {tok}"}

        art_hdr = auth_user("sambalpuri_weaver@weaveid.in", "Weaver!1234", "artisan", "Ramesh Meher (Sambalpuri)")
        buyer_hdr = auth_user("boutique_buyer@weaveid.in", "Buyer!1234", "buyer", "Kalinga Heritage Boutique")
        admin_tok = client.post(
            "/api/auth/login", json={"email": "admin_demo@weaveid.in", "password": "AdminDemo!123"}
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        client.patch(
            "/api/artisans/me",
            headers=art_hdr,
            json={
                "state": "Odisha",
                "city": "Sambalpur",
                "textile_specialization": "Sambalpuri Ikat",
                "years_of_experience": 18,
                "preferred_language": "or",
            },
        )

        # =====================================================================
        # SCENARIO 1: Sambalpuri Ikat Order — INR 35,000 Full Lifecycle
        # =====================================================================
        prod = client.post(
            "/api/products",
            headers=art_hdr,
            json={
                "name": "Sambalpuri Silk Ikat Batch (Demo)",
                "description": "Double-ikat traditional handloom mulberry silk sarees",
                "clothing_category": "signature_sarees",
                "fabric_material": "Mulberry Silk",
                "textile_style": "Sambalpuri Ikat",
                "region": "Sambalpur, Odisha",
                "manufacturing_claim": "handwoven",
                "asking_price_paise": 3500000,
                "production_cost_paise": 2500000,
                "minimum_acceptable_price_paise": 3200000,
                "max_discount_pct": "10.00",
                "available_stock": 4,
            },
        ).json()
        pid = prod["id"]
        pub_app = client.post(
            "/api/chat/voice-proposal",
            headers=art_hdr,
            json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 4, "unit_price_paise": 3500000},
        ).json()
        app_res = client.post(
            f"/api/approvals/{pub_app['approval_id']}/approve",
            headers=art_hdr,
            json={"reason": "Publish Sambalpuri demo product", "idempotency_key": "pub-ord1"},
        )
        assert app_res.status_code == 200, app_res.text

        master_img = _make_textured_swatch(seed=101, variation=False)
        fp_resp = client.post(
            "/api/fingerprints/register",
            headers=art_hdr,
            data={"product_id": str(pid), "piece_code": "SAMB-DEMO-01", "region_label": "pallu_border"},
            files={"file": ("sambalpuri_master.png", master_img, "image/png")},
        )
        assert fp_resp.status_code == 201, fp_resp.text
        fp_id = fp_resp.json()["fingerprint_id"]

        order1 = client.post(
            "/api/orders",
            headers=buyer_hdr,
            json={"product_id": pid, "quantity": 1, "unit_price_paise": 3500000},
        ).json()
        oid1 = order1["id"]
        conf1 = client.post(f"/api/orders/{oid1}/request-confirmation", headers=art_hdr).json()
        assert (
            client.post(
                f"/api/approvals/{conf1['approval_id']}/approve",
                headers=art_hdr,
                json={"reason": "Confirming Sambalpuri Ikat order", "idempotency_key": "ord1-conf"},
            ).status_code
            == 200
        )

        esc1 = client.post(f"/api/orders/{oid1}/escrow", headers=buyer_hdr, json={}).json()
        eid1 = esc1["id"]
        assert (
            client.post(
                f"/api/escrow/{eid1}/fund",
                headers=buyer_hdr,
                json={"expected_amount_paise": 3500000, "buyer_confirmed": True, "idempotency_key": "fund-ord1"},
            ).status_code
            == 200
        )

        milestones = client.get(f"/api/escrow/{eid1}/milestones", headers=buyer_hdr).json()
        m1, m2, m3 = milestones[0], milestones[1], milestones[2]

        # Milestone 1 (30% = 997,500 paise)
        client.post(
            f"/api/escrow/{eid1}/milestones/{m1['id']}/evidence",
            headers=art_hdr,
            data={"evidence_type": m1["required_evidence_type"], "description": "Mulberry silk yarn & natural tie-dye receipt"},
            files={"file": ("m1_yarn.png", master_img, "image/png")},
        )
        client.post(f"/api/escrow/{eid1}/milestones/{m1['id']}/submit", headers=art_hdr, json={"note": "Yarn acquired"})
        client.post(f"/api/escrow/{eid1}/milestones/{m1['id']}/review", headers=buyer_hdr, json={"approved": True, "comments": "Yarn approved"})
        client.post(f"/api/escrow/{eid1}/milestones/{m1['id']}/request-approval", headers=art_hdr)
        assert (
            client.post(
                f"/api/escrow/{eid1}/milestones/{m1['id']}/release",
                headers=buyer_hdr,
                json={"idempotency_key": "rel-ord1-m1"},
            ).status_code
            == 200
        )

        # Milestone 2 (30% = 997,500 paise)
        client.post(
            f"/api/escrow/{eid1}/milestones/{m2['id']}/evidence",
            headers=art_hdr,
            data={"evidence_type": m2["required_evidence_type"], "description": "Loom ikat weaving 65% complete"},
            files={"file": ("m2_loom.png", master_img, "image/png")},
        )
        client.post(f"/api/escrow/{eid1}/milestones/{m2['id']}/submit", headers=art_hdr, json={"note": "Loom progress submitted"})
        client.post(f"/api/escrow/{eid1}/milestones/{m2['id']}/review", headers=buyer_hdr, json={"approved": True, "comments": "Weave motif verified"})
        client.post(f"/api/escrow/{eid1}/milestones/{m2['id']}/request-approval", headers=art_hdr)
        assert (
            client.post(
                f"/api/escrow/{eid1}/milestones/{m2['id']}/release",
                headers=buyer_hdr,
                json={"idempotency_key": "rel-ord1-m2"},
            ).status_code
            == 200
        )

        # Dispatch with fingerprint lock, confirm receipt, verify fabric, accept delivery
        assert (
            client.post(
                f"/api/orders/{oid1}/dispatch",
                headers=art_hdr,
                json={
                    "shipping_reference": "INDPOST-SAMB-991",
                    "courier_name": "India Post Parcel",
                    "expected_delivery_date": "2026-12-09",
                    "final_product_evidence_note": "Packed with handloom tag & sealed swatch",
                    "fingerprint_id": fp_id,
                },
            ).status_code
            == 200
        )
        assert client.post(f"/api/orders/{oid1}/delivery/confirm-receipt", headers=buyer_hdr).status_code == 200

        delivery_img = _make_textured_swatch(seed=101, variation=True)
        ver_resp = client.post(
            f"/api/orders/{oid1}/delivery/verify",
            headers=buyer_hdr,
            files={"file": ("sambalpuri_delivery.png", delivery_img, "image/png")},
        ).json()

        manual_needed = ver_resp["outcome"] != "MATCH"
        assert (
            client.post(
                f"/api/orders/{oid1}/delivery/accept",
                headers=buyer_hdr,
                json={
                    "manual_review_approved": manual_needed,
                    "manual_review_note": "Buyer inspected Sambalpuri weave consistency" if manual_needed else "",
                },
            ).status_code
            == 200
        )

        # Milestone 3 (40% = 1,330,000 paise + 175,000 commission)
        client.post(
            f"/api/escrow/{eid1}/milestones/{m3['id']}/evidence",
            headers=art_hdr,
            data={"evidence_type": m3["required_evidence_type"], "description": "Delivery receipt & inspection matched"},
        )
        client.post(f"/api/escrow/{eid1}/milestones/{m3['id']}/request-approval", headers=art_hdr)
        final_esc1 = client.post(
            f"/api/escrow/{eid1}/milestones/{m3['id']}/release",
            headers=buyer_hdr,
            json={"idempotency_key": "rel-ord1-m3"},
        ).json()

        recon1 = client.get(f"/api/escrow/{eid1}/reconciliation", headers=buyer_hdr).json()
        integrity1 = client.get(f"/api/escrow/{eid1}/integrity", headers=buyer_hdr).json()
        ledger1 = client.get(f"/api/escrow/{eid1}/ledger", headers=buyer_hdr).json()

        # =====================================================================
        # SCENARIO 2: Dispute Freeze & Authorized Unreleased Refund (INR 20,000)
        # =====================================================================
        prod2 = client.post(
            "/api/products",
            headers=art_hdr,
            json={
                "name": "Sambalpuri Cotton Ikat Stole Batch",
                "description": "Handwoven cotton ikat stoles",
                "clothing_category": "everyday",
                "fabric_material": "Organic Cotton",
                "textile_style": "Sambalpuri Ikat",
                "region": "Sambalpur, Odisha",
                "manufacturing_claim": "handwoven",
                "asking_price_paise": 2000000,
                "production_cost_paise": 1300000,
                "minimum_acceptable_price_paise": 1800000,
                "max_discount_pct": "10.00",
                "available_stock": 4,
            },
        ).json()
        pid2 = prod2["id"]
        pub_app2 = client.post(
            "/api/chat/voice-proposal",
            headers=art_hdr,
            json={"proposed_action": "publish_listing", "product_id": pid2, "quantity": 4, "unit_price_paise": 2000000},
        ).json()
        app_res2 = client.post(
            f"/api/approvals/{pub_app2['approval_id']}/approve",
            headers=art_hdr,
            json={"reason": "Publish cotton batch", "idempotency_key": "pub-ord2"},
        )
        assert app_res2.status_code == 200, app_res2.text
        order2 = client.post(
            "/api/orders",
            headers=buyer_hdr,
            json={"product_id": pid2, "quantity": 1, "unit_price_paise": 2000000},
        ).json()
        oid2 = order2["id"]
        conf2 = client.post(f"/api/orders/{oid2}/request-confirmation", headers=art_hdr).json()
        client.post(
            f"/api/approvals/{conf2['approval_id']}/approve",
            headers=art_hdr,
            json={"reason": "Confirming cotton batch", "idempotency_key": "ord2-conf"},
        )
        esc2 = client.post(f"/api/orders/{oid2}/escrow", headers=buyer_hdr, json={}).json()
        eid2 = esc2["id"]
        client.post(
            f"/api/escrow/{eid2}/fund",
            headers=buyer_hdr,
            json={"expected_amount_paise": 2000000, "buyer_confirmed": True, "idempotency_key": "fund-ord2"},
        )
        ms2 = client.get(f"/api/escrow/{eid2}/milestones", headers=buyer_hdr).json()
        client.post(
            f"/api/escrow/{eid2}/milestones/{ms2[0]['id']}/evidence",
            headers=art_hdr,
            data={"evidence_type": ms2[0]["required_evidence_type"], "description": "Cotton yarn purchase bill"},
        )
        client.post(f"/api/escrow/{eid2}/milestones/{ms2[0]['id']}/request-approval", headers=art_hdr)
        client.post(
            f"/api/escrow/{eid2}/milestones/{ms2[0]['id']}/release",
            headers=buyer_hdr,
            json={"idempotency_key": "rel-ord2-m1"},
        )

        # Open dispute -> freezes M2 and M3
        disp = client.post(
            f"/api/orders/{oid2}/disputes",
            headers=buyer_hdr,
            json={
                "reason": "Dye bleed & warp mismatch reported",
                "description": "Sample loom progress photo showed unexpected dye bleed across warp threads.",
            },
        ).json()
        did = disp["id"]
        client.post(
            f"/api/disputes/{did}/evidence",
            headers=buyer_hdr,
            data={"description": "Buyer attached inspection close-up notes"},
        )
        # Verify M2 release is blocked while DISPUTED
        blocked_rel = client.post(
            f"/api/escrow/{eid2}/milestones/{ms2[1]['id']}/request-approval",
            headers=art_hdr,
        )
        assert blocked_rel.status_code == 409

        # Admin resolves via REFUND_UNRELEASED (refunds remaining 1,430,000 paise)
        resolved_disp = client.post(
            f"/api/disputes/{did}/resolve",
            headers=admin_hdr,
            json={
                "outcome": "REFUND_UNRELEASED",
                "notes": "Milestone 1 yarn advance retained; unreleased balance INR 14,300 refunded to simulated buyer.",
            },
        ).json()
        recon2 = client.get(f"/api/escrow/{eid2}/reconciliation", headers=admin_hdr).json()
        integrity2 = client.get(f"/api/escrow/{eid2}/integrity", headers=admin_hdr).json()
        ledger2 = client.get(f"/api/escrow/{eid2}/ledger", headers=admin_hdr).json()

        report = {
            "generated_at": str(final_esc1.get("completed_at")),
            "is_simulated": True,
            "sambalpuri_ikat_order_demo": {
                "order_code": order1["order_code"],
                "gross_order_paise": final_esc1["total_order_amount_paise"],
                "commission_rate_bps": final_esc1["commission_rate_bps"],
                "platform_commission_paise": final_esc1["platform_commission_paise"],
                "artisan_entitlement_paise": final_esc1["artisan_entitlement_paise"],
                "milestones": [
                    {
                        "sequence": m["sequence_order"],
                        "name": m["milestone_name"],
                        "percentage": m["percentage_allocation"],
                        "amount_paise": m["amount_paise"],
                        "status": m["status"],
                        "release_status": m["release_status"],
                    }
                    for m in final_esc1["milestones"]
                ],
                "delivery_verification": {
                    "verification_id": ver_resp["verification_id"],
                    "outcome": ver_resp["outcome"],
                    "similarity_score": ver_resp["similarity_score"],
                },
                "final_escrow_status": final_esc1["status"],
                "reconciliation": recon1,
                "ledger_integrity": integrity1,
                "ledger_events_count": len(ledger1),
            },
            "dispute_resolution_demo": {
                "order_code": order2["order_code"],
                "dispute_id": resolved_disp["id"],
                "dispute_status": resolved_disp["status"],
                "resolution_outcome": resolved_disp["resolution_outcome"],
                "blocked_during_freeze_http_status": blocked_rel.status_code,
                "reconciliation": recon2,
                "ledger_integrity": integrity2,
                "ledger_events_count": len(ledger2),
            },
        }

        out_path = ROOT_DIR / "reports" / "financial_reconciliation.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        engine.dispose()


if __name__ == "__main__":
    main()
