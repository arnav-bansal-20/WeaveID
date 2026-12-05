"""Automated test suite covering Phase 2 WeaveID backend requirements."""

from __future__ import annotations

import io
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from PIL import Image
from sqlalchemy import inspect, text

from app.database import create_app_engine
from app.models.ai_approval import ApprovalRequest
from app.models.marketplace import Product
from app.models.user import User
from app.security.jwt import create_access_token
from app.services.business_rules import (
    compute_minimum_permitted_price_paise,
    validate_offer_price,
    validate_stock_availability,
)


def _register(client, email: str, role: str = "artisan", full_name: str = "Test User") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": full_name,
            "role": role,
            "state": "Odisha",
            "village_or_town": "Sambalpur",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (40, 40)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=(180, 90, 60)).save(buf, format=fmt)
    return buf.getvalue()


def test_health_and_seeded_counts(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert data["catalogue_count"] == 123
    assert data["simulated_buyers_count"] == 30


def test_sqlite_foreign_keys_and_alembic_migration(tmp_path: Path):
    mig_db = tmp_path / "mig_test.db"
    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{mig_db.as_posix()}")
    command.upgrade(alembic_cfg, "head")

    engine = create_app_engine(f"sqlite:///{mig_db.as_posix()}")
    tables = set(inspect(engine).get_table_names())
    expected = {
        "roles",
        "users",
        "artisan_profiles",
        "buyer_profiles",
        "catalogue_items",
        "products",
        "product_images",
        "product_inventory",
        "buyer_requirements",
        "buyer_matches",
        "negotiations",
        "orders",
        "order_items",
        "conversation_sessions",
        "conversation_messages",
        "approval_requests",
        "approval_decisions",
        "fabric_fingerprints",
        "verification_records",
        "escrow_accounts",
        "escrow_milestones",
        "transaction_events",
    }
    assert expected.issubset(tables)
    with engine.connect() as conn:
        fk_on = conn.execute(text("PRAGMA foreign_keys;")).scalar()
        assert fk_on == 1
    engine.dispose()


def test_registration_login_jwt_and_admin_block(test_db_and_client):
    client, Session, _settings = test_db_and_client

    # Prevent admin self-registration
    bad = client.post(
        "/api/auth/register",
        json={"email": "hacker@example.com", "password": "StrongPassword!123", "full_name": "Admin", "role": "admin"},
    )
    assert bad.status_code == 403

    # Register artisan & verify password is not stored in plaintext
    reg = _register(client, "artisan1@example.com", role="artisan", full_name="Asha Weaver")
    with Session() as db:
        u = db.query(User).filter(User.email == "artisan1@example.com").first()
        assert u is not None
        assert u.password_hash != "StrongPassword!123"
        assert u.password_hash.startswith("$argon2")

    # Wrong password rejected
    bad_login = client.post("/api/auth/login", json={"email": "artisan1@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    # Valid login + /api/auth/me
    login = client.post("/api/auth/login", json={"email": "artisan1@example.com", "password": "StrongPassword!123"})
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/auth/me", headers=_auth_header(token))
    assert me.status_code == 200
    assert me.json()["role"] == "artisan"

    # Expired token rejected
    expired_tok, _ = create_access_token(user_id=reg["user"]["id"], role_name="artisan", expires_minutes=-5)
    exp_resp = client.get("/api/auth/me", headers=_auth_header(expired_tok))
    assert exp_resp.status_code == 401


def test_catalogue_routes_filters_and_all_123_image_paths(test_db_and_client):
    client, _Session, _settings = test_db_and_client

    # Fixed facet routes must resolve before /{catalogue_id}
    assert len(client.get("/api/catalogue/regions").json()["values"]) >= 28
    assert "saree" in client.get("/api/catalogue/categories").json()["values"]
    assert "signature_sarees" in client.get("/api/catalogue/collections").json()["values"]

    # Search and filtering
    search = client.get("/api/catalogue?q=Banarasi").json()
    assert search["total"] >= 2
    assert all(item["is_ai_generated"] is True for item in search["items"])
    assert all(item["origin_verified"] is False for item in search["items"])

    assam_women = client.get("/api/catalogue?region=Assam&gender=women").json()
    assert assam_women["total"] >= 1
    assert any(i["id"] == "W005" for i in assam_women["items"])

    # Fetch all 123 items and verify every static image URL responds 200
    all_items = client.get("/api/catalogue?page=1&page_size=200").json()
    assert all_items["total"] == 123
    assert len(all_items["items"]) == 123
    for item in all_items["items"]:
        img_resp = client.get(item["image_url"])
        assert img_resp.status_code == 200, f"Failed static image {item['image_url']}"
        assert len(img_resp.content) > 100

    # Detail lookup
    w001 = client.get("/api/catalogue/W001")
    assert w001.status_code == 200
    assert w001.json()["id"] == "W001"


def test_artisan_profile_and_role_protection(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    artisan = _register(client, "art_prof@example.com", role="artisan")
    buyer = _register(client, "buyer_prof@example.com", role="buyer")

    # Buyer cannot access artisan profile endpoint
    assert client.get("/api/artisans/me", headers=_auth_header(buyer["access_token"])).status_code == 403
    assert client.get("/api/artisans/me").status_code == 401

    me = client.get("/api/artisans/me", headers=_auth_header(artisan["access_token"]))
    assert me.status_code == 200
    upd = client.patch(
        "/api/artisans/me",
        headers=_auth_header(artisan["access_token"]),
        json={"textile_specialization": "Sambalpuri Ikat", "production_capacity_monthly": 25},
    )
    assert upd.status_code == 200
    assert upd.json()["textile_specialization"] == "Sambalpuri Ikat"
    assert upd.json()["production_capacity_monthly"] == 25


def test_products_ownership_privacy_approval_and_image_upload(test_db_and_client):
    client, Session, _settings = test_db_and_client
    art1 = _register(client, "art1@example.com", role="artisan", full_name="Artisan One")
    art2 = _register(client, "art2@example.com", role="artisan", full_name="Artisan Two")
    buyer = _register(client, "buyer1@example.com", role="buyer", full_name="Buyer One")

    # Buyer cannot create product
    prod_payload = {
        "name": "Handloom Sambalpuri Saree",
        "clothing_category": "Saree",
        "fabric_material": "Cotton",
        "textile_style": "Sambalpuri Ikat",
        "region": "Odisha",
        "production_cost_paise": 180000,
        "asking_price_paise": 350000,
        "minimum_acceptable_price_paise": 300000,
        "max_discount_pct": "10.00",
        "available_stock": 10,
        "production_time_days": 14,
    }
    assert client.post("/api/products", headers=_auth_header(buyer["access_token"]), json=prod_payload).status_code == 403

    # Artisan creates product -> starts as draft
    created = client.post("/api/products", headers=_auth_header(art1["access_token"]), json=prod_payload)
    assert created.status_code == 201
    prod_data = created.json()
    prod_id = prod_data["id"]
    assert prod_data["listing_status"] == "draft"
    assert prod_data["minimum_permitted_price_paise"] == 315000  # max(300000, 350000*0.9)

    # Another artisan cannot edit or upload images
    assert client.patch(
        f"/api/products/{prod_id}", headers=_auth_header(art2["access_token"]), json={"name": "Hijacked"}
    ).status_code == 403
    assert client.post(
        f"/api/products/{prod_id}/images",
        headers=_auth_header(art2["access_token"]),
        files={"file": ("saree.png", _make_image_bytes(), "image/png")},
    ).status_code == 403

    # Draft is hidden from buyers
    assert client.get(f"/api/products/{prod_id}", headers=_auth_header(buyer["access_token"])).status_code == 403

    # Cannot publish without explicit backend APPROVED ApprovalRequest
    unapproved_pub = client.patch(
        f"/api/products/{prod_id}",
        headers=_auth_header(art1["access_token"]),
        json={"listing_status": "published"},
    )
    assert unapproved_pub.status_code == 403

    # Record explicit backend approval then publish
    with Session() as db:
        db.add(
            ApprovalRequest(
                approving_user_id=art1["user"]["id"],
                proposed_action="publish_listing",
                product_id=prod_id,
                quantity=10,
                unit_price_paise=350000,
                total_value_paise=3500000,
                status="APPROVED",
                summary="Artisan approved publishing listing",
            )
        )
        db.commit()

    published = client.patch(
        f"/api/products/{prod_id}",
        headers=_auth_header(art1["access_token"]),
        json={"listing_status": "published"},
    )
    assert published.status_code == 200
    assert published.json()["listing_status"] == "published"

    # Buyer can view published listing, and private pricing MUST NOT be exposed
    buyer_view = client.get(f"/api/products/{prod_id}", headers=_auth_header(buyer["access_token"]))
    assert buyer_view.status_code == 200
    bjson = buyer_view.json()
    for secret_field in (
        "production_cost_paise",
        "minimum_acceptable_price_paise",
        "max_discount_pct",
        "minimum_permitted_price_paise",
        "reserved_stock",
    ):
        assert secret_field not in bjson

    # Valid image upload succeeds, invalid image rejected
    good_up = client.post(
        f"/api/products/{prod_id}/images",
        headers=_auth_header(art1["access_token"]),
        files={"file": ("../../evil_name.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert good_up.status_code == 201
    assert ".." not in good_up.json()["image_url"]

    bad_ext = client.post(
        f"/api/products/{prod_id}/images",
        headers=_auth_header(art1["access_token"]),
        files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    bad_bytes = client.post(
        f"/api/products/{prod_id}/images",
        headers=_auth_header(art1["access_token"]),
        files={"file": ("fake.png", b"not actually a png", "image/png")},
    )
    assert bad_bytes.status_code == 400


def test_business_rules_floor_and_inventory():
    assert compute_minimum_permitted_price_paise(350000, 300000, Decimal("10.00")) == 315000
    assert compute_minimum_permitted_price_paise(350000, 330000, Decimal("10.00")) == 330000
    ok, floor = validate_offer_price(315000, 350000, 300000, Decimal("10.00"))
    assert ok is True and floor == 315000
    low_ok, _ = validate_offer_price(314999, 350000, 300000, Decimal("10.00"))
    assert low_ok is False

    validate_stock_availability(5, available_stock=10, reserved_stock=2)
    try:
        validate_stock_availability(9, available_stock=10, reserved_stock=2)
        assert False, "Expected ValueError on over-committed stock"
    except ValueError:
        pass


def test_ai_chat_and_voice_session_isolation(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    u1 = _register(client, "chat1@example.com", role="artisan")
    u2 = _register(client, "chat2@example.com", role="buyer")

    chat_res = client.post(
        "/api/chat",
        headers=_auth_header(u1["access_token"]),
        json={"message": "Explain Muga silk"},
    )
    assert chat_res.status_code == 200
    sid = chat_res.json()["session_id"]

    # User 1 can read own messages; User 2 is blocked (403)
    assert client.get(f"/api/chat/sessions/{sid}/messages", headers=_auth_header(u1["access_token"])).status_code == 200
    assert client.get(f"/api/chat/sessions/{sid}/messages", headers=_auth_header(u2["access_token"])).status_code == 403

    # Voice start & ownership check on end
    vstart = client.post("/api/voice/start", headers=_auth_header(u1["access_token"]), json={"language": "hi"})
    assert vstart.status_code == 200
    room = vstart.json()["room_name"]

    assert client.post(
        "/api/voice/end", headers=_auth_header(u2["access_token"]), json={"room_name": room}
    ).status_code == 403
    vend = client.post("/api/voice/end", headers=_auth_header(u1["access_token"]), json={"room_name": room})
    assert vend.status_code == 200
    assert vend.json()["status"] == "ended"


def test_simulated_buyers_imported_without_fabricated_contacts(test_db_and_client):
    client, _Session, _settings = test_db_and_client
    art = _register(client, "art_buy@example.com", role="artisan")
    resp = client.get("/api/buyers/simulated", headers=_auth_header(art["access_token"]))
    assert resp.status_code == 200
    buyers = resp.json()
    assert len(buyers) == 30
    assert all(b["is_simulated"] is True for b in buyers)
    assert any(b["external_buyer_code"] == "WB001" for b in buyers)
    assert any(b["external_buyer_code"] == "WB030" for b in buyers)
