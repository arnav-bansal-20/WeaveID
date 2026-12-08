"""Fabric fingerprinting and verification ORM models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FabricFingerprint(Base):
    """Registered reference fabric photograph, extracted SIFT/ORB descriptors, and DINOv2 embedding."""

    __tablename__ = "fabric_fingerprints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    artisan_id: Mapped[int | None] = mapped_column(
        ForeignKey("artisan_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    piece_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    region_label: Mapped[str] = mapped_column(String(120), default="overall", nullable=False)
    image_storage_path: Mapped[str] = mapped_column(String(255), nullable=False)
    processed_image_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    image_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    extraction_method: Mapped[str] = mapped_column(String(64), default="SIFT+ORB+DINOv2", nullable=False)
    feature_index_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)

    sift_descriptor_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    orb_descriptor_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dinov2_embedding_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sift_keypoint_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    orb_keypoint_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    quality_status: Mapped[str] = mapped_column(String(48), default="OK", nullable=False)
    blur_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    brightness_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    image_width: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    algorithm_version: Mapped[str] = mapped_column(String(64), default="hybrid-cv-v1", nullable=False)
    model_version: Mapped[str] = mapped_column(String(120), default="facebook/dinov2-small", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    verifications: Mapped[list[VerificationRecord]] = relationship(
        "VerificationRecord", back_populates="fingerprint", cascade="all, delete-orphan"
    )


class VerificationRecord(Base):
    """Stores fabric verification attempts (note: visual consistency != handloom/origin proof)."""

    __tablename__ = "verification_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fingerprint_id: Mapped[int] = mapped_column(
        ForeignKey("fabric_fingerprints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submitted_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    verification_image_path: Mapped[str] = mapped_column(String(255), nullable=False)
    processed_image_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    visualization_image_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)

    outcome: Mapped[str] = mapped_column(
        String(48), default="UNCERTAIN", nullable=False, index=True
    )  # MATCH | MISMATCH | UNCERTAIN | INSUFFICIENT_IMAGE_QUALITY | POSSIBLE_REUSED_IMAGE
    quality_status: Mapped[str] = mapped_column(String(48), default="OK", nullable=False)
    exact_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    sift_match_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    orb_match_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ransac_inlier_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ransac_inlier_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    spatial_coverage: Mapped[float | None] = mapped_column(Float, nullable=True)
    homography_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    dinov2_similarity: Mapped[float | None] = mapped_column(Float, nullable=True)
    similarity_score: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)

    method_used: Mapped[str] = mapped_column(String(120), default="hybrid-cv-v1", nullable=False)
    algorithms_used: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    decision_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommended_next_action: Mapped[str] = mapped_column(Text, default="", nullable=False)
    processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(64), default="hybrid-cv-v1", nullable=False)
    model_version: Mapped[str] = mapped_column(String(120), default="facebook/dinov2-small", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    fingerprint: Mapped[FabricFingerprint] = relationship("FabricFingerprint", back_populates="verifications")
