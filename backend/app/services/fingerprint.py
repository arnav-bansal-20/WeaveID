"""Fabric fingerprint registry & verification (pgvector cosine similarity on Postgres)."""

from __future__ import annotations

import math
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, Forbidden, NotFound, Unprocessable
from app.models.enums import FingerprintStatus, ImagePurpose
from app.models.fingerprint import Fingerprint, FingerprintVerification
from app.models.listing import Listing
from app.models.user import User
from app.services.audit import record_audit
from app.services.images import get_image_for_owner
from app.services.ml.base import LoomClassifier, PatchEmbedder
from app.services.storage import ObjectStorage


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def register_fingerprint(
    db: Session,
    *,
    weaver: User,
    image_id: uuid.UUID,
    listing_id: uuid.UUID | None,
    patch_note: str,
    storage: ObjectStorage,
    classifier: LoomClassifier,
    embedder: PatchEmbedder,
) -> Fingerprint:
    img = get_image_for_owner(db, image_id, weaver, expected_purpose=ImagePurpose.FINGERPRINT)

    existing = db.scalar(select(Fingerprint).where(Fingerprint.image_id == img.id))
    if existing:
        raise Conflict("a fingerprint is already registered for this image")

    if listing_id is not None:
        listing = db.get(Listing, listing_id)
        if not listing:
            raise NotFound("listing not found")
        if listing.weaver_id != weaver.id:
            raise Forbidden("you do not own this listing")

    image_bytes = storage.get_bytes(img.object_key)

    # Gate 1: handloom-vs-powerloom classifier MUST pass before we compute or store a fingerprint.
    cls = classifier.classify(image_bytes)
    threshold = get_settings().classifier_handloom_threshold
    if cls.label != "handloom" or cls.score < threshold:
        record_audit(
            db,
            actor=weaver,
            action="fingerprint.rejected_classifier",
            entity_type="image",
            entity_id=img.id,
            meta={"label": cls.label, "score": round(cls.score, 4), "threshold": threshold},
        )
        db.commit()
        raise Unprocessable(
            f"fabric rejected by handloom classifier ({cls.label}, confidence {cls.score:.2f} < {threshold:.2f})",
            code="classifier_rejected",
        )

    emb = embedder.embed(image_bytes)
    fp = Fingerprint(
        weaver_id=weaver.id,
        listing_id=listing_id,
        image_id=img.id,
        patch_note=patch_note,
        embedding=emb.vector,
        model_version=emb.model_version,
        classifier_label=cls.label,
        classifier_score=cls.score,
        status=FingerprintStatus.ACTIVE.value,
    )
    db.add(fp)
    db.flush()
    record_audit(
        db,
        actor=weaver,
        action="fingerprint.register",
        entity_type="fingerprint",
        entity_id=fp.id,
        to_state=fp.status,
        meta={"listing_id": str(listing_id) if listing_id else None, "model": emb.model_version},
    )
    db.commit()
    db.refresh(fp)
    return fp


def verify_fingerprint(
    db: Session,
    *,
    actor: User,
    fingerprint_id: uuid.UUID,
    probe_image_id: uuid.UUID,
    commission_id: uuid.UUID | None,
    storage: ObjectStorage,
    embedder: PatchEmbedder,
    expected_purpose: ImagePurpose | None = None,
    commit: bool = True,
) -> FingerprintVerification:
    fp = db.get(Fingerprint, fingerprint_id)
    if not fp or fp.status != FingerprintStatus.ACTIVE.value:
        raise NotFound("active fingerprint not found")

    probe_img = get_image_for_owner(db, probe_image_id, actor, expected_purpose=expected_purpose)
    probe_bytes = storage.get_bytes(probe_img.object_key)
    probe_emb = embedder.embed(probe_bytes)

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        distance = db.scalar(
            select(Fingerprint.embedding.cosine_distance(probe_emb.vector)).where(Fingerprint.id == fp.id)
        )
        similarity = float(1.0 - float(distance))
    else:
        similarity = _cosine(fp.embedding, probe_emb.vector)

    threshold = get_settings().fingerprint_similarity_threshold
    passed = similarity >= threshold

    ver = FingerprintVerification(
        fingerprint_id=fp.id,
        requested_by=actor.id,
        image_id=probe_img.id,
        commission_id=commission_id,
        similarity=round(similarity, 6),
        threshold=threshold,
        passed=passed,
    )
    db.add(ver)
    db.flush()
    record_audit(
        db,
        actor=actor,
        action="fingerprint.verify",
        entity_type="fingerprint",
        entity_id=fp.id,
        meta={"verification_id": str(ver.id), "similarity": ver.similarity, "passed": passed},
    )
    if commit:
        db.commit()
        db.refresh(ver)
    return ver
