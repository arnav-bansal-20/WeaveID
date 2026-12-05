"""Regression tests for Phase 6 frontend-support backend extensions."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.config import Settings


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def _reg(client, email: str, role: str, name: str) -> dict:
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name, "role": role, "state": "Odisha"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def _png_bytes(seed: int = 12) -> bytes:
    rng = np.random.default_rng(seed)
    arr = rng.integers(40, 220, size=(320, 320, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def p6_env(test_db_and_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    client, SessionLocal, test_settings = test_db_and_client
    storage_dir = (tmp_path / "storage").resolve()
    for sub in ("product_images", "fingerprints", "verification_images", "escrow_evidence"):
        (storage_dir / sub).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Settings, "storage_dir", property(lambda self: storage_dir))
    return client, SessionLocal, test_settings


def test_product_filters_fingerprint_image_auth_and_image_ai_chat(p6_env):
    client, _Session, _settings = p6_env
    art = _reg(client, "p6_art@weaveid.in", "artisan", "Artisan P6")
    buy_a = _reg(client, "p6_buya@weaveid.in", "buyer", "Buyer A P6")
    buy_b = _reg(client, "p6_buyb@weaveid.in", "buyer", "Buyer B P6")

    prod = client.post(
        "/api/products",
        headers=_hdr(art["access_token"]),
        json={
            "name": "Sambalpuri Heritage Silk",
            "clothing_category": "Saree",
            "fabric_material": "Silk",
            "textile_style": "Sambalpuri Ikat",
            "region": "Odisha",
            "production_cost_paise": 200000,
            "asking_price_paise": 350000,
            "minimum_acceptable_price_paise": 310000,
            "max_discount_pct": "5.00",
            "available_stock": 5,
        },
    ).json()
    pid = prod["id"]
    pub = client.post(
        "/api/chat/voice-proposal",
        headers=_hdr(art["access_token"]),
        json={"proposed_action": "publish_listing", "product_id": pid, "quantity": 5, "unit_price_paise": 350000},
    ).json()
    client.post(f"/api/approvals/{pub['approval_id']}/approve", headers=_hdr(art["access_token"]), json={"reason": "ok"})

    # Filtered GET /api/products
    assert len(client.get("/api/products?q=Sambalpuri&region=Odisha&max_price_paise=400000").json()) == 1
    assert len(client.get("/api/products?region=Gujarat").json()) == 0

    # Register fingerprint -> authorized image endpoint protects against outsiders
    fp = client.post(
        "/api/fingerprints/register",
        headers=_hdr(art["access_token"]),
        data={"product_id": str(pid), "piece_code": "P6-SAMB", "region_label": "border"},
        files={"file": ("swatch.png", _png_bytes(), "image/png")},
    ).json()
    fid = fp["fingerprint_id"]
    assert client.get(f"/api/fingerprints/{fid}/image", headers=_hdr(art["access_token"])).status_code == 200
    assert client.get(f"/api/fingerprints/{fid}/image", headers=_hdr(buy_b["access_token"])).status_code == 403

    # Order created by Buy A grants Buy A access to enriched OrderResponse + fingerprint image
    ord_res = client.post("/api/orders", headers=_hdr(buy_a["access_token"]), json={"product_id": pid, "quantity": 1, "unit_price_paise": 350000}).json()
    assert ord_res["product_name"] == "Sambalpuri Heritage Silk"
    assert client.get(f"/api/fingerprints/{fid}/image", headers=_hdr(buy_a["access_token"])).status_code == 200

    # Role-aware chat persona + image analysis endpoint
    b_chat = client.post("/api/chat", headers=_hdr(buy_a["access_token"]), json={"message": "Help me shop"}).json()
    assert "WeaveID Shopping and Fabric Verification Assistant" in b_chat["reply"]

    a_chat = client.post("/api/chat", headers=_hdr(art["access_token"]), json={"message": "Help me sell"}).json()
    assert "WeaveID Artisan Business Assistant" in a_chat["reply"]

    img_chat = client.post(
        "/api/chat/analyze-image",
        headers=_hdr(buy_a["access_token"]),
        data={"question": "Find Sambalpuri sarees like this photo", "language": "en"},
        files={"file": ("sambalpuri.png", _png_bytes(99), "image/png")},
    )
    assert img_chat.status_code == 200, img_chat.text
    ij = img_chat.json()
    assert ij["detected_properties"]["width"] == 320
    assert len(ij["suggested_catalogue_items"]) >= 1
