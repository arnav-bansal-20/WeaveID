"""Automated tests for WeaveID Phase 3 Fabric Fingerprinting & Verification Engine."""

from __future__ import annotations

import io
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image, ImageFilter

from app.config import Settings
from app.models.marketplace import Order, OrderItem, Product
from app.models.user import BuyerProfile
from app.routers.fingerprints import get_fingerprint_engine
from app.services.fingerprint_service import FabricFingerprintEngine
from app.services.fingerprinting import FingerprintThresholds
from app.services.fingerprinting.classical_cv import (
    ExtractedFeatures,
    extract_orb_features,
    extract_sift_features,
    match_and_verify_ransac,
)
from app.services.fingerprinting.dinov2_embedder import get_dinov2_embedder
from app.services.fingerprinting.hybrid_engine import run_hybrid_verification
from app.services.fingerprinting.preprocessing import decode_and_preprocess
from app.services.fingerprinting.vector_index import FabricVectorIndex, IndexEntry


def _make_rich_woven_swatch(
    seed: int = 42,
    size: tuple[int, int] = (480, 480),
    base_rgb: tuple[int, int, int] = (165, 130, 95),
    motif: str = "circles",
) -> bytes:
    """Create a deterministic high-texture multi-motif textile-like RGB image."""
    rng = np.random.default_rng(seed)
    h, w = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = base_rgb

    # Woven warp/weft thread variation
    for y in range(0, h, 4):
        delta = int(rng.integers(-22, 23))
        img[y : y + 2, :, 0] = np.clip(base_rgb[0] + delta, 20, 240)
        img[y : y + 2, :, 1] = np.clip(base_rgb[1] - delta, 20, 240)
    for x in range(0, w, 5):
        delta = int(rng.integers(-22, 23))
        img[:, x : x + 2, 2] = np.clip(base_rgb[2] + delta, 20, 240)

    # Unique non-repeating asymmetric embroidery/border features across the canvas
    for _ in range(95):
        cx = int(rng.integers(25, w - 25))
        cy = int(rng.integers(25, h - 25))
        r = int(rng.integers(6, 22))
        col = tuple(int(c) for c in rng.integers(30, 235, size=3))
        if motif == "circles":
            cv2.circle(img, (cx, cy), r, col, int(rng.integers(1, 3)))
            cv2.line(
                img,
                (cx - r, cy),
                (cx + int(rng.integers(-r, r + 1)), cy + int(rng.integers(-r, r + 1))),
                (240, 220, 180),
                1,
            )
        else:
            cv2.rectangle(img, (cx - r, cy - r), (cx + r, cy + r), col, 2)
            cv2.line(img, (cx - r, cy - r), (cx + r, cy + r), (20, 40, 120), 2)

    buf = io.BytesIO()
    Image.fromarray(img).save(buf, format="PNG")
    return buf.getvalue()


def _register_user(client, email: str, role: str = "artisan") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": f"User {email}",
            "role": role,
            "state": "Assam",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_product(client, token: str) -> int:
    resp = client.post(
        "/api/products",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Assam Muga Silk Swatch",
            "clothing_category": "Saree",
            "fabric_material": "Silk",
            "textile_style": "Muga",
            "region": "Assam",
            "production_cost_paise": 500000,
            "asking_price_paise": 800000,
            "minimum_acceptable_price_paise": 700000,
            "max_discount_pct": "10.00",
            "available_stock": 2,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_preprocessing_blur_dark_small_and_exif():
    # Crisp rich image passes
    swatch_bytes = _make_rich_woven_swatch(seed=10)
    prep = decode_and_preprocess(swatch_bytes, filename="swatch.png")
    assert prep.quality_status == "OK"
    assert prep.blur_score >= 45.0
    assert prep.clahe_gray_array.shape == (480, 480)

    # Blurry image detected
    with Image.open(io.BytesIO(swatch_bytes)) as im:
        blur_im = im.filter(ImageFilter.GaussianBlur(radius=6))
        buf = io.BytesIO()
        blur_im.save(buf, format="PNG")
    blur_prep = decode_and_preprocess(buf.getvalue(), filename="blurry.png")
    assert blur_prep.quality_status == "INSUFFICIENT_IMAGE_QUALITY"
    assert "blurry" in blur_prep.guidance_message.lower()

    # Too small image detected
    with Image.open(io.BytesIO(swatch_bytes)) as im:
        small_im = im.resize((120, 120))
        buf_s = io.BytesIO()
        small_im.save(buf_s, format="PNG")
    small_prep = decode_and_preprocess(buf_s.getvalue(), filename="small.png")
    assert small_prep.quality_status == "INSUFFICIENT_IMAGE_QUALITY"
    assert "below minimum" in small_prep.guidance_message.lower()

    # Too dark image detected
    dark_arr = np.full((320, 320, 3), 10, dtype=np.uint8)
    buf_d = io.BytesIO()
    Image.fromarray(dark_arr).save(buf_d, format="PNG")
    dark_prep = decode_and_preprocess(buf_d.getvalue(), filename="dark.png")
    assert dark_prep.quality_status == "INSUFFICIENT_IMAGE_QUALITY"
    assert "dark" in dark_prep.guidance_message.lower()


def test_sift_orb_ransac_and_insufficient_features():
    swatch_bytes = _make_rich_woven_swatch(seed=77)
    prep = decode_and_preprocess(swatch_bytes)
    sift_feat = extract_sift_features(prep.clahe_gray_array)
    orb_feat = extract_orb_features(prep.clahe_gray_array)

    assert sift_feat.keypoint_count >= 100
    assert sift_feat.descriptors.dtype == np.float32
    assert orb_feat.keypoint_count >= 100
    assert orb_feat.descriptors.dtype == np.uint8

    # Insufficient keypoints handling
    sparse = ExtractedFeatures(
        method="SIFT",
        keypoint_count=3,
        keypoints_xy=np.zeros((3, 2), dtype=np.float32),
        keypoints_size=np.ones((3,), dtype=np.float32),
        keypoints_angle=np.zeros((3,), dtype=np.float32),
        descriptors=np.zeros((3, 128), dtype=np.float32),
    )
    res_sparse = match_and_verify_ransac(sparse, sift_feat, (480, 480))
    assert res_sparse.insufficient_features is True
    assert res_sparse.inlier_count == 0

    hyb_sparse = run_hybrid_verification(
        query_prep=prep,
        ref_sha256="different_sha",
        ref_rgb=prep.rgb_array,
        ref_sift=sparse,
        ref_orb=None,
        ref_dinov2=None,
        enable_dinov2=False,
    )
    assert hyb_sparse.verification_status == "UNCERTAIN"


def test_dinov2_and_faiss_index(tmp_path: Path):
    embedder = get_dinov2_embedder()
    if not embedder.is_available:
        pytest.skip("DINOv2 weights not available locally")

    b1 = _make_rich_woven_swatch(seed=101)
    b2 = _make_rich_woven_swatch(seed=202)
    p1 = decode_and_preprocess(b1)
    p2 = decode_and_preprocess(b2)

    v1 = embedder.extract_embedding(p1.rgb_array)
    v2 = embedder.extract_embedding(p2.rgb_array)
    assert v1 is not None and v1.shape == (384,)
    assert v2 is not None and v2.shape == (384,)
    assert abs(float(np.linalg.norm(v1)) - 1.0) < 1e-4

    idx_dir = tmp_path / "faiss_idx"
    index = FabricVectorIndex(idx_dir, dim=384)
    index.add_embedding(IndexEntry(fingerprint_id=1, piece_code="P1", product_id=1, artisan_id=1), v1)
    index.add_embedding(IndexEntry(fingerprint_id=2, piece_code="P2", product_id=2, artisan_id=1), v2)

    hits = index.search(v1, top_k=2)
    assert hits[0]["fingerprint_id"] == 1
    assert hits[0]["cosine_similarity"] > 0.99
    assert index.check_consistency({1, 2})["is_consistent"] is True

    # Persistence reload check
    reloaded = FabricVectorIndex(idx_dir, dim=384)
    assert reloaded.check_consistency({1, 2})["is_consistent"] is True


def test_end_to_end_fingerprint_api_auth_matching_and_history(
    test_db_and_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    client, Session, test_settings = test_db_and_client

    # Isolate fingerprint & verification storage in tmp_path
    fp_dir = tmp_path / "storage" / "fingerprints"
    ver_dir = tmp_path / "storage" / "verification_images"
    idx_dir = tmp_path / "storage" / "faiss_index"
    fp_dir.mkdir(parents=True, exist_ok=True)
    ver_dir.mkdir(parents=True, exist_ok=True)
    idx_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(Settings, "storage_dir", property(lambda self: tmp_path / "storage"))
    monkeypatch.setattr(Settings, "fingerprints_dir", property(lambda self: fp_dir))
    monkeypatch.setattr(Settings, "verification_images_dir", property(lambda self: ver_dir))
    monkeypatch.setattr(Settings, "faiss_index_dir", property(lambda self: idx_dir))

    # Override verification static mount in the test app to serve from tmp_path/storage/verification_images
    from fastapi.staticfiles import StaticFiles

    client.app.dependency_overrides[get_fingerprint_engine] = lambda: FabricFingerprintEngine(settings=test_settings)
    for route in client.app.routes:
        if getattr(route, "path", None) == "/storage/verification_images":
            route.app = StaticFiles(directory=str(ver_dir))

    art1 = _register_user(client, "fp_art1@example.com", role="artisan")
    art2 = _register_user(client, "fp_art2@example.com", role="artisan")
    buyer_other = _register_user(client, "fp_buyer_other@example.com", role="buyer")
    buyer_order = _register_user(client, "fp_buyer_order@example.com", role="buyer")

    prod_id = _create_product(client, art1["access_token"])

    # Create an order linking buyer_order to prod_id
    with Session() as db:
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == buyer_order["user"]["id"]).first()
        prod = db.get(Product, prod_id)
        ord_row = Order(
            order_code="ORD-FP-TEST-1",
            buyer_profile_id=bp.id,
            artisan_id=prod.artisan_id,
            total_amount_paise=800000,
            status="approved",
            is_simulated=True,
        )
        db.add(ord_row)
        db.flush()
        db.add(
            OrderItem(
                order_id=ord_row.id,
                product_id=prod_id,
                quantity=1,
                unit_price_paise=800000,
                line_total_paise=800000,
            )
        )
        db.commit()

    swatch_a = _make_rich_woven_swatch(seed=501)
    swatch_similar = _make_rich_woven_swatch(seed=999)
    swatch_diff = _make_rich_woven_swatch(seed=777, base_rgb=(45, 70, 145), motif="squares")

    # Unauthenticated & cross-artisan ownership rejected
    assert (
        client.post(
            "/api/fingerprints/register",
            data={"product_id": str(prod_id)},
            files={"file": ("swatch.png", swatch_a, "image/png")},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/fingerprints/register",
            headers={"Authorization": f"Bearer {art2['access_token']}"},
            data={"product_id": str(prod_id)},
            files={"file": ("swatch.png", swatch_a, "image/png")},
        ).status_code
        == 403
    )

    # Invalid file rejected (400) and blurry file rejected (422)
    assert (
        client.post(
            "/api/fingerprints/register",
            headers={"Authorization": f"Bearer {art1['access_token']}"},
            data={"product_id": str(prod_id)},
            files={"file": ("bad.txt", b"not an image", "text/plain")},
        ).status_code
        == 400
    )
    with Image.open(io.BytesIO(swatch_a)) as im:
        blur_buf = io.BytesIO()
        im.filter(ImageFilter.GaussianBlur(radius=6)).save(blur_buf, format="PNG")
    assert (
        client.post(
            "/api/fingerprints/register",
            headers={"Authorization": f"Bearer {art1['access_token']}"},
            data={"product_id": str(prod_id)},
            files={"file": ("blurry.png", blur_buf.getvalue(), "image/png")},
        ).status_code
        == 422
    )

    # Valid registration succeeds
    reg_res = client.post(
        "/api/fingerprints/register",
        headers={"Authorization": f"Bearer {art1['access_token']}"},
        data={"product_id": str(prod_id), "piece_code": "MUGA-TEST-01", "region_label": "border"},
        files={"file": ("swatch_a.png", swatch_a, "image/png")},
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_json = reg_res.json()
    fp_id = reg_json["fingerprint_id"]
    assert reg_json["piece_code"] == "MUGA-TEST-01"
    assert reg_json["sift_keypoint_count"] >= 50
    assert reg_json["orb_keypoint_count"] >= 50

    # Unrelated buyer blocked from verify/history; order-linked buyer allowed
    assert (
        client.post(
            f"/api/fingerprints/{fp_id}/verify",
            headers={"Authorization": f"Bearer {buyer_other['access_token']}"},
            files={"file": ("dup.png", swatch_a, "image/png")},
        ).status_code
        == 403
    )

    # 1. Exact duplicate check -> POSSIBLE_REUSED_IMAGE
    dup_res = client.post(
        f"/api/fingerprints/{fp_id}/verify",
        headers={"Authorization": f"Bearer {buyer_order['access_token']}"},
        files={"file": ("dup.png", swatch_a, "image/png")},
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["verification_status"] == "POSSIBLE_REUSED_IMAGE"
    assert dup_res.json()["exact_duplicate"] is True

    # 2. Rotated image (15 deg) -> MATCH + visualization served
    with Image.open(io.BytesIO(swatch_a)) as im:
        arr = np.asarray(im.convert("RGB"))
        h, w = arr.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), 15.0, 1.12)
        rot_arr = cv2.warpAffine(arr, M, (w, h), borderMode=cv2.BORDER_REFLECT_101)
        rot_buf = io.BytesIO()
        Image.fromarray(rot_arr).save(rot_buf, format="JPEG", quality=92)

    rot_res = client.post(
        f"/api/fingerprints/{fp_id}/verify",
        headers={"Authorization": f"Bearer {buyer_order['access_token']}"},
        files={"file": ("rotated.jpg", rot_buf.getvalue(), "image/jpeg")},
    )
    assert rot_res.status_code == 200
    rot_json = rot_res.json()
    assert rot_json["verification_status"] == "MATCH"
    assert rot_json["ransac_inlier_count"] >= 15
    assert rot_json["matching_visualization_url"] is not None
    viz_resp = client.get(rot_json["matching_visualization_url"])
    assert viz_resp.status_code == 200

    # 3. Cropped overlapping image (75%) -> MATCH
    with Image.open(io.BytesIO(swatch_a)) as im:
        crop_im = im.crop((40, 50, 420, 430))
        crop_buf = io.BytesIO()
        crop_im.save(crop_buf, format="JPEG", quality=92)

    crop_res = client.post(
        f"/api/fingerprints/{fp_id}/verify",
        headers={"Authorization": f"Bearer {art1['access_token']}"},
        files={"file": ("crop.jpg", crop_buf.getvalue(), "image/jpeg")},
    )
    assert crop_res.status_code == 200
    assert crop_res.json()["verification_status"] == "MATCH"

    # 4. Visually different fabric swatch -> MISMATCH
    diff_res = client.post(
        f"/api/fingerprints/{fp_id}/verify",
        headers={"Authorization": f"Bearer {buyer_order['access_token']}"},
        files={"file": ("diff.png", swatch_diff, "image/png")},
    )
    assert diff_res.status_code == 200
    assert diff_res.json()["verification_status"] == "MISMATCH"

    # 5. Similar-looking distinct piece -> must NEVER be accepted as MATCH
    sim_res = client.post(
        f"/api/fingerprints/{fp_id}/verify",
        headers={"Authorization": f"Bearer {buyer_order['access_token']}"},
        files={"file": ("similar.png", swatch_similar, "image/png")},
    )
    assert sim_res.status_code == 200
    assert sim_res.json()["verification_status"] in {"UNCERTAIN", "MISMATCH"}

    # 6. History persisted (5 records)
    hist_res = client.get(
        f"/api/fingerprints/{fp_id}/history",
        headers={"Authorization": f"Bearer {buyer_order['access_token']}"},
    )
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 5

    # 6. FAISS similarity search (artisan allowed, buyer blocked)
    assert (
        client.post(
            "/api/fingerprints/search",
            headers={"Authorization": f"Bearer {buyer_order['access_token']}"},
            files={"file": ("query.jpg", crop_buf.getvalue(), "image/jpeg")},
        ).status_code
        == 403
    )
    search_res = client.post(
        "/api/fingerprints/search",
        headers={"Authorization": f"Bearer {art1['access_token']}"},
        files={"file": ("query.jpg", crop_buf.getvalue(), "image/jpeg")},
    )
    assert search_res.status_code == 200
    sjson = search_res.json()
    assert sjson["dinov2_available"] is True
    assert len(sjson["matches"]) == 1
    assert sjson["matches"][0]["fingerprint_id"] == fp_id
