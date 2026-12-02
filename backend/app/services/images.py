"""Strict image validation, EXIF/GPS stripping via full pixel re-encoding, and private upload."""

from __future__ import annotations

import hashlib
import io
import uuid

from fastapi import UploadFile
from PIL import Image as PilImage
from PIL import ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.errors import AppError, Forbidden, NotFound, Unprocessable
from app.models.enums import ImagePurpose, Role
from app.models.image import Image
from app.models.user import User
from app.services.audit import record_audit
from app.services.storage import ObjectStorage

# Allowed formats: (MIME, Pillow format name, file extension, encode kwargs)
_FORMATS: dict[str, tuple[str, str, dict]] = {
    "image/jpeg": ("JPEG", "jpg", {"quality": 92, "optimize": True}),
    "image/png": ("PNG", "png", {"optimize": True}),
    "image/webp": ("WEBP", "webp", {"quality": 92, "method": 4}),
}


def _sniff_magic_mime(data: bytes) -> str | None:
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


async def read_capped(upload: UploadFile, max_bytes: int) -> bytes:
    """Read at most max_bytes + 1 so an oversized upload cannot exhaust memory."""
    buf = bytearray()
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise AppError("file exceeds maximum upload size", code="payload_too_large", status_code=413)
    if not buf:
        raise Unprocessable("empty file")
    return bytes(buf)


def validate_and_sanitize_image(raw: bytes, declared_content_type: str | None) -> tuple[bytes, str, int, int]:
    """Verify MIME + magic bytes + Pillow decode, then re-encode onto a clean canvas (zero metadata)."""
    s = get_settings()
    if len(raw) > s.max_upload_bytes:
        raise AppError("file exceeds maximum upload size", code="payload_too_large", status_code=413)

    declared = (declared_content_type or "").split(";")[0].strip().lower()
    if declared not in _FORMATS:
        raise Unprocessable("unsupported image content type; use image/jpeg, image/png, or image/webp")

    sniffed = _sniff_magic_mime(raw)
    if sniffed != declared:
        raise Unprocessable("file header does not match declared content type")

    pil_format, _, save_kwargs = _FORMATS[declared]
    PilImage.MAX_IMAGE_PIXELS = s.max_image_pixels

    try:
        with PilImage.open(io.BytesIO(raw)) as probe:
            if probe.format != pil_format:
                raise Unprocessable("decoded format mismatch")
            probe.verify()

        with PilImage.open(io.BytesIO(raw)) as src:
            transposed = ImageOps.exif_transpose(src)
            width, height = transposed.size
            if width * height > s.max_image_pixels:
                raise Unprocessable("image dimensions exceed pixel limit")
            if width < s.min_image_side or height < s.min_image_side:
                raise Unprocessable(f"image must be at least {s.min_image_side}x{s.min_image_side}px")

            # Copy pure pixel data onto a brand-new image so EXIF, GPS, XMP, IPTC, ICC, and comments vanish.
            if pil_format == "JPEG":
                converted = transposed.convert("RGB")
            elif transposed.mode not in ("RGB", "RGBA", "L"):
                converted = transposed.convert("RGBA" if "A" in transposed.getbands() else "RGB")
            else:
                converted = transposed

            clean = PilImage.frombytes(converted.mode, converted.size, converted.tobytes())

            out = io.BytesIO()
            clean.save(out, format=pil_format, **save_kwargs)
            sanitized = out.getvalue()
    except Unprocessable:
        raise
    except PilImage.DecompressionBombError:
        raise Unprocessable("decompression bomb rejected") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise Unprocessable("corrupt or unreadable image") from None

    return sanitized, declared, width, height


async def store_uploaded_image(
    db,
    storage: ObjectStorage,
    *,
    user: User,
    upload: UploadFile,
    purpose: ImagePurpose,
) -> Image:
    s = get_settings()
    raw = await read_capped(upload, s.max_upload_bytes)
    sanitized, mime, width, height = validate_and_sanitize_image(raw, upload.content_type)
    _, ext, _ = _FORMATS[mime]

    # Random UUID object key — client-supplied filename is never touched.
    key = f"{purpose.value}/{uuid.uuid4().hex}.{ext}"
    storage.put_bytes(key, sanitized, mime)

    img = Image(
        owner_id=user.id,
        object_key=key,
        purpose=purpose.value,
        mime=mime,
        width=width,
        height=height,
        size_bytes=len(sanitized),
        sha256=hashlib.sha256(sanitized).hexdigest(),
    )
    db.add(img)
    db.flush()
    record_audit(
        db,
        actor=user,
        action="image.upload",
        entity_type="image",
        entity_id=img.id,
        meta={"purpose": purpose.value, "size_bytes": img.size_bytes},
    )
    db.commit()
    db.refresh(img)
    return img


def get_image_for_owner(db, image_id: uuid.UUID, user: User, *, expected_purpose: ImagePurpose | None = None) -> Image:
    img = db.get(Image, image_id)
    if not img:
        raise NotFound("image not found")
    if img.owner_id != user.id and user.role != Role.ADMIN.value:
        raise Forbidden("you do not own this image")
    if expected_purpose and img.purpose != expected_purpose.value:
        raise Unprocessable(f"image purpose must be '{expected_purpose.value}'")
    return img
