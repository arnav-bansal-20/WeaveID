"""Configurable thresholds and constants for hybrid fabric fingerprinting (provisional prototype defaults)."""

from __future__ import annotations

from dataclasses import dataclass

ALGORITHM_VERSION = "hybrid-cv-v1"
DINOV2_MODEL_ID = "facebook/dinov2-small"

CAPTURE_GUIDANCE_STEPS = (
    "Capture 1 overall photograph of the full textile piece.",
    "Capture 1 close-up photograph focusing sharply on the weave/thread texture.",
    "Capture 1 photograph of a distinctive border, motif, or marked fabric region.",
    "For verification, photograph the same physical region under bright, diffuse lighting without flash glare.",
)


@dataclass(frozen=True)
class FingerprintThresholds:
    # Image quality & preprocessing
    min_width: int = 256
    min_height: int = 256
    max_resize_dim: int = 1024
    blur_laplacian_var_min: float = 45.0
    brightness_min: float = 30.0
    brightness_max: float = 235.0

    # Classical CV feature extraction & matching
    max_features: int = 2000
    min_keypoints_required: int = 15
    sift_lowe_ratio: float = 0.75
    orb_lowe_ratio: float = 0.78
    min_good_matches_for_ransac: int = 8
    ransac_reproj_threshold: float = 5.0

    # Geometric & hybrid decision thresholds (provisional until validated on physical fabric pairs)
    match_min_inliers: int = 15
    match_min_inlier_ratio: float = 0.25
    match_min_spatial_coverage: float = 0.08
    match_min_dinov2_similarity: float = 0.72

    uncertain_min_inliers: int = 8
    uncertain_min_dinov2_similarity: float = 0.78
