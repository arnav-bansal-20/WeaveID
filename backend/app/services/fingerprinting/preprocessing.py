"""Fabric image decoding, EXIF correction, quality assessment, CLAHE contrast normalization, and safe storage."""

from __future__ import annotations

import hashlib
import io
import uuid
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.services.fingerprinting import FingerprintThresholds

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass
class PreprocessedFabricImage:
    original_sha256: str
    original_format: str
    original_width: int
    original_height: int
    processed_width: int
    processed_height: int
    blur_score: float
    brightness_mean: float
    contrast_std: float
    quality_status: str  # "OK" | "INSUFFICIENT_IMAGE_QUALITY"
    quality_issues: list[str]
    guidance_message: str
    rgb_array: np.ndarray
    clahe_gray_array: np.ndarray


def decode_and_preprocess(
    raw_bytes: bytes,
    filename: str | None = None,
    thresholds: FingerprintThresholds | None = None,
    crop_box: tuple[float, float, float, float] | None = None,
) -> PreprocessedFabricImage:
    """Decode raw bytes via Pillow, validate quality, and produce CLAHE-normalized grayscale & RGB arrays."""
    cfg = thresholds or FingerprintThresholds()
    if filename:
        ext = Path(filename).suffix.lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported image extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}")
    if not raw_bytes:
        raise ValueError("Uploaded image file is empty")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            orig_fmt = (img.format or "JPEG").upper()
            if orig_fmt not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError(f"Unsupported image format '{orig_fmt}'")
            img = ImageOps.exif_transpose(img)
            img.load()
            rgb_img = img.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Uploaded file is not a valid or decodable image") from exc

    orig_w, orig_h = rgb_img.size

    if crop_box is not None:
        x0, y0, x1, y1 = crop_box
        if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
            raise ValueError("Normalized crop_box must satisfy 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")
        rgb_img = rgb_img.crop((int(x0 * orig_w), int(y0 * orig_h), int(x1 * orig_w), int(y1 * orig_h)))

    crop_w, crop_h = rgb_img.size

    # Preserve aspect ratio when resizing down to max_resize_dim
    scale = min(1.0, cfg.max_resize_dim / max(crop_w, crop_h))
    if scale < 1.0:
        proc_w = max(1, int(round(crop_w * scale)))
        proc_h = max(1, int(round(crop_h * scale)))
        rgb_resized = rgb_img.resize((proc_w, proc_h), Image.Resampling.LANCZOS)
    else:
        proc_w, proc_h = crop_w, crop_h
        rgb_resized = rgb_img

    rgb_arr = np.asarray(rgb_resized, dtype=np.uint8)
    gray_raw = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2GRAY)

    # Quality metrics computed before CLAHE so dark/washed-out lighting and blur are measured honestly
    blur_score = float(cv2.Laplacian(gray_raw, cv2.CV_64F).var())
    brightness_mean = float(gray_raw.mean())
    contrast_std = float(gray_raw.std())

    issues: list[str] = []
    if crop_w < cfg.min_width or crop_h < cfg.min_height:
        issues.append(
            f"Resolution {crop_w}x{crop_h} is below minimum {cfg.min_width}x{cfg.min_height}px. "
            "Move camera closer or upload an uncropped high-resolution photo."
        )
    if blur_score < cfg.blur_laplacian_var_min:
        issues.append(
            f"Image appears blurry (sharpness score {blur_score:.1f} < {cfg.blur_laplacian_var_min:.1f}). "
            "Hold the camera steady and tap to focus on the fabric threads."
        )
    if brightness_mean < cfg.brightness_min:
        issues.append(
            f"Image is too dark (mean brightness {brightness_mean:.1f} < {cfg.brightness_min:.1f}). "
            "Retake in bright, even daylight."
        )
    elif brightness_mean > cfg.brightness_max:
        issues.append(
            f"Image is overexposed (mean brightness {brightness_mean:.1f} > {cfg.brightness_max:.1f}). "
            "Avoid direct flash glare on the textile."
        )

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    clahe_gray = clahe.apply(gray_raw)

    quality_status = "INSUFFICIENT_IMAGE_QUALITY" if issues else "OK"
    guidance = " ".join(issues) if issues else "Image quality is suitable for fabric fingerprinting."

    return PreprocessedFabricImage(
        original_sha256=sha256,
        original_format=orig_fmt,
        original_width=orig_w,
        original_height=orig_h,
        processed_width=proc_w,
        processed_height=proc_h,
        blur_score=round(blur_score, 3),
        brightness_mean=round(brightness_mean, 3),
        contrast_std=round(contrast_std, 3),
        quality_status=quality_status,
        quality_issues=issues,
        guidance_message=guidance,
        rgb_array=rgb_arr,
        clahe_gray_array=clahe_gray,
    )


def save_original_and_processed(
    raw_bytes: bytes,
    preprocessed: PreprocessedFabricImage,
    base_dir: Path,
    prefix: str,
) -> tuple[Path, Path]:
    """Save original image untouched and CLAHE grayscale image separately with safe UUID filenames."""
    originals_dir = (base_dir / "originals").resolve()
    processed_dir = (base_dir / "processed").resolve()
    originals_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    ext_map = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
    ext = ext_map.get(preprocessed.original_format, ".jpg")
    uid = uuid.uuid4().hex[:12]

    orig_path = (originals_dir / f"{prefix}_{uid}{ext}").resolve()
    proc_path = (processed_dir / f"{prefix}_{uid}_clahe.png").resolve()
    orig_path.write_bytes(raw_bytes)
    cv2.imwrite(str(proc_path), preprocessed.clahe_gray_array)
    return orig_path, proc_path
