"""Pydantic schemas for fabric fingerprint registration, verification, history, and similarity search."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class FingerprintRegisterResponse(BaseModel):
    fingerprint_id: int
    product_id: int
    artisan_id: int | None
    piece_code: str
    region_label: str
    image_sha256: str
    quality_status: str
    blur_score: float | None
    brightness_mean: float | None
    image_width: int
    image_height: int
    sift_keypoint_count: int
    orb_keypoint_count: int
    dinov2_indexed: bool
    vector_index_backend: str
    duplicate_image_detected: bool
    duplicate_piece_codes: list[str]
    algorithm_version: str
    model_version: str
    capture_guidance: list[str]
    created_at: datetime


class FingerprintSummaryResponse(BaseModel):
    fingerprint_id: int
    product_id: int
    artisan_id: int | None
    piece_code: str
    region_label: str
    image_sha256: str
    quality_status: str
    sift_keypoint_count: int
    orb_keypoint_count: int
    algorithm_version: str
    model_version: str
    status: str
    created_at: datetime


class VerificationResponse(BaseModel):
    fingerprint_id: int
    verification_id: int
    verification_status: str
    image_quality_status: str
    exact_duplicate: bool
    sift_match_count: int | None
    orb_match_count: int | None
    ransac_inlier_count: int | None
    ransac_inlier_ratio: float | None
    spatial_coverage: float | None
    homography_valid: bool | None
    dinov2_similarity: float | None
    algorithms_used: list[str]
    decision_explanation: str
    recommended_next_action: str
    matching_visualization_url: str | None
    processing_time_ms: int
    algorithm_version: str
    model_version: str
    created_at: datetime


class FingerprintSearchMatch(BaseModel):
    fingerprint_id: int
    piece_code: str
    product_id: int
    cosine_similarity: float
    index_backend: str


class FingerprintSearchResponse(BaseModel):
    query_quality_status: str
    dinov2_available: bool
    index_backend: str
    disclaimer: str = Field(
        default="Nearest-neighbour visual similarity alone does not prove physical fabric identity or handloom origin."
    )
    matches: list[FingerprintSearchMatch]
