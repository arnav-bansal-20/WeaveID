"""Safe product image validation and storage handling using Pillow."""

from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
FORMAT_TO_EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
FORMAT_TO_MIME = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


async def save_validated_product_image(
    upload: UploadFile,
    target_dir: Path,
    product_id: int,
    max_bytes: int,
) -> dict[str, object]:
    """Validate uploaded file size, extension, and Pillow decoding, then write with a safe UUID name."""
    raw_name = Path(upload.filename or "upload").name
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    payload = await upload.read(max_bytes + 1)
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image file is empty")
    if len(payload) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {max_bytes} bytes",
        )

    try:
        with Image.open(io.BytesIO(payload)) as img:
            img.verify()
        with Image.open(io.BytesIO(payload)) as img:
            actual_fmt = (img.format or "").upper()
            if actual_fmt not in FORMAT_TO_EXT:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported decoded image format '{actual_fmt}'",
                )
            img = ImageOps.exif_transpose(img)
            img.load()
            width, height = img.size

            safe_ext = FORMAT_TO_EXT[actual_fmt]
            safe_filename = f"prod_{product_id}_{uuid.uuid4().hex}{safe_ext}"
            product_dir = (target_dir / str(product_id)).resolve()
            if target_dir.resolve() not in product_dir.parents:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path")
            product_dir.mkdir(parents=True, exist_ok=True)
            dest = (product_dir / safe_filename).resolve()
            if product_dir not in dest.parents:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid destination path")

            save_img = img.convert("RGB") if actual_fmt == "JPEG" and img.mode not in ("RGB", "L") else img
            save_img.save(dest, format=actual_fmt, quality=92)
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid or decodable image",
        ) from exc

    final_bytes = dest.read_bytes()
    return {
        "file_path": f"{product_id}/{safe_filename}",
        "original_filename": raw_name[:255],
        "content_type": FORMAT_TO_MIME[actual_fmt],
        "file_size_bytes": len(final_bytes),
        "width": width,
        "height": height,
        "sha256": hashlib.sha256(final_bytes).hexdigest(),
    }
