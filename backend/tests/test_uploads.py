from __future__ import annotations

import io
import os

import pytest
from fastapi.testclient import TestClient
from PIL import Image as PilImage

from app.core import config as config_mod
from app.services.storage import InMemoryStorage
from tests.conftest import auth_headers, make_image_bytes, register_and_login


def test_upload_strips_exif_and_gps_and_uses_random_key(client: TestClient, mem_storage: InMemoryStorage):
    weaver = register_and_login(client, "weaver_img@test.example", "weaver")
    raw_with_gps = make_image_bytes("JPEG", with_exif_gps=True)

    # Confirm the fixture actually carries EXIF + GPS before upload.
    with PilImage.open(io.BytesIO(raw_with_gps)) as before:
        assert len(before.getexif()) > 0
        assert 0x8825 in before.getexif()

    resp = client.post(
        "/api/v1/images",
        headers=auth_headers(weaver["access"]),
        data={"purpose": "listing"},
        files={"file": ("../../etc/passwd.jpg", raw_with_gps, "image/jpeg")},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert "passwd" not in str(body)

    # Inspect the actual bytes written to private object storage:
    assert len(mem_storage.objects) == 1
    stored_key, (stored_bytes, stored_mime) = next(iter(mem_storage.objects.items()))
    assert stored_key.startswith("listing/") and stored_key.endswith(".jpg")
    assert "passwd" not in stored_key
    assert stored_mime == "image/jpeg"

    with PilImage.open(io.BytesIO(stored_bytes)) as after:
        assert len(after.getexif()) == 0
        assert b"CameraMaker" not in stored_bytes
        assert b"PhoneModel" not in stored_bytes

    # Presigned URL is short-lived and signed.
    presign = client.get(f"/api/v1/images/{body['id']}/url", headers=auth_headers(weaver["access"]))
    assert presign.status_code == 200
    assert presign.json()["expires_in"] == 300
    assert "X-Amz-Signature=" in presign.json()["url"]


def test_upload_rejects_magic_mismatch_svg_corrupt_tiny_and_oversize(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    weaver = register_and_login(client, "weaver_val@test.example", "weaver")
    h = auth_headers(weaver["access"])

    # 1. Script disguised as image/jpeg -> magic-byte check rejects (422).
    r = client.post(
        "/api/v1/images",
        headers=h,
        data={"purpose": "listing"},
        files={"file": ("shell.jpg", b"<?php system($_GET['x']); ?>", "image/jpeg")},
    )
    assert r.status_code == 422

    # 2. Valid PNG bytes declared as image/jpeg -> mismatch rejected (422).
    png_bytes = make_image_bytes("PNG")
    r = client.post(
        "/api/v1/images",
        headers=h,
        data={"purpose": "listing"},
        files={"file": ("mismatch.jpg", png_bytes, "image/jpeg")},
    )
    assert r.status_code == 422

    # 3. SVG (XSS risk) rejected (422).
    r = client.post(
        "/api/v1/images",
        headers=h,
        data={"purpose": "listing"},
        files={"file": ("xss.svg", b"<svg onload=alert(1)/>", "image/svg+xml")},
    )
    assert r.status_code == 422

    # 4. Valid JPEG header followed by truncated garbage -> Pillow verify rejects (422).
    r = client.post(
        "/api/v1/images",
        headers=h,
        data={"purpose": "listing"},
        files={"file": ("corrupt.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF\x00garbage", "image/jpeg")},
    )
    assert r.status_code == 422

    # 5. Image smaller than minimum 64x64 patch size rejected (422).
    tiny = make_image_bytes("PNG", size=(16, 16))
    r = client.post(
        "/api/v1/images",
        headers=h,
        data={"purpose": "fingerprint"},
        files={"file": ("tiny.png", tiny, "image/png")},
    )
    assert r.status_code == 422

    # 6. Oversized upload rejected with 413.
    monkeypatch.setenv("WEAVEID_MAX_UPLOAD_BYTES", "2048")
    config_mod.get_settings.cache_clear()
    bigger = PilImage.frombytes("RGB", (64, 64), os.urandom(64 * 64 * 3))
    buf = io.BytesIO()
    bigger.save(buf, format="PNG")
    big_bytes = buf.getvalue()
    assert len(big_bytes) > 2048
    r = client.post(
        "/api/v1/images",
        headers=h,
        data={"purpose": "listing"},
        files={"file": ("big.png", big_bytes, "image/png")},
    )
    assert r.status_code == 413


def test_upload_role_purpose_restriction(client: TestClient):
    buyer = register_and_login(client, "buyer_up@test.example", "buyer")
    png = make_image_bytes("PNG")
    # Buyer cannot upload fingerprint/listing images; only delivery verification photos.
    for forbidden_purpose in ("listing", "fingerprint", "progress"):
        r = client.post(
            "/api/v1/images",
            headers=auth_headers(buyer["access"]),
            data={"purpose": forbidden_purpose},
            files={"file": ("p.png", png, "image/png")},
        )
        assert r.status_code == 403
    ok = client.post(
        "/api/v1/images",
        headers=auth_headers(buyer["access"]),
        data={"purpose": "delivery"},
        files={"file": ("d.png", png, "image/png")},
    )
    assert ok.status_code == 201
