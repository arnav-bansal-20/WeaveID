"""Hybrid fabric verification engine combining quality checks, SHA-256 duplicate checks, SIFT, ORB, RANSAC, and DINOv2."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.services.fingerprinting import ALGORITHM_VERSION, DINOV2_MODEL_ID, FingerprintThresholds
from app.services.fingerprinting.classical_cv import (
    ExtractedFeatures,
    extract_orb_features,
    extract_sift_features,
    match_and_verify_ransac,
    render_match_visualization,
)
from app.services.fingerprinting.dinov2_embedder import DINOv2Embedder, cosine_similarity, get_dinov2_embedder
from app.services.fingerprinting.preprocessing import PreprocessedFabricImage


@dataclass
class HybridVerificationResult:
    verification_status: str  # MATCH | MISMATCH | UNCERTAIN | INSUFFICIENT_IMAGE_QUALITY | POSSIBLE_REUSED_IMAGE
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
    visualization_path: Path | None
    processing_time_ms: int
    algorithm_version: str = ALGORITHM_VERSION
    model_version: str = DINOV2_MODEL_ID


def run_hybrid_verification(
    *,
    query_prep: PreprocessedFabricImage,
    ref_sha256: str,
    ref_rgb: np.ndarray,
    ref_sift: ExtractedFeatures,
    ref_orb: ExtractedFeatures | None,
    ref_dinov2: np.ndarray | None,
    thresholds: FingerprintThresholds | None = None,
    embedder: DINOv2Embedder | None = None,
    visualization_output_path: Path | None = None,
    enable_dinov2: bool = True,
) -> HybridVerificationResult:
    """Evaluate whether a verification photograph is visually consistent with a registered swatch."""
    t0 = time.perf_counter()
    cfg = thresholds or FingerprintThresholds()
    algos: list[str] = ["SHA-256", "QualityGate"]

    # 1. Image quality gate
    if query_prep.quality_status != "OK":
        return HybridVerificationResult(
            verification_status="INSUFFICIENT_IMAGE_QUALITY",
            image_quality_status=query_prep.quality_status,
            exact_duplicate=False,
            sift_match_count=None,
            orb_match_count=None,
            ransac_inlier_count=None,
            ransac_inlier_ratio=None,
            spatial_coverage=None,
            homography_valid=None,
            dinov2_similarity=None,
            algorithms_used=algos,
            decision_explanation=query_prep.guidance_message,
            recommended_next_action="Retake a sharp, well-lit close-up photograph of the registered fabric region.",
            visualization_path=None,
            processing_time_ms=int((time.perf_counter() - t0) * 1000),
        )

    # 2. Exact digital duplicate detection (SHA-256)
    if query_prep.original_sha256 == ref_sha256:
        return HybridVerificationResult(
            verification_status="POSSIBLE_REUSED_IMAGE",
            image_quality_status=query_prep.quality_status,
            exact_duplicate=True,
            sift_match_count=None,
            orb_match_count=None,
            ransac_inlier_count=None,
            ransac_inlier_ratio=None,
            spatial_coverage=None,
            homography_valid=None,
            dinov2_similarity=None,
            algorithms_used=algos,
            decision_explanation=(
                "Uploaded file matches the exact SHA-256 hash of the registered photograph. "
                "An identical digital file may represent reused photographic evidence and does not confirm physical presence."
            ),
            recommended_next_action="Capture a fresh live photograph of the physical textile at a slight angle under current lighting.",
            visualization_path=None,
            processing_time_ms=int((time.perf_counter() - t0) * 1000),
        )

    # 3. Classical CV: SIFT + RANSAC
    ref_hw = (ref_rgb.shape[0], ref_rgb.shape[1])
    query_sift = extract_sift_features(query_prep.clahe_gray_array, max_features=cfg.max_features)
    sift_res = match_and_verify_ransac(query_sift, ref_sift, ref_hw, cfg)
    algos.extend(["SIFT", "RANSAC"])

    # 4. Complementary ORB + Hamming
    orb_match_count: int | None = None
    orb_inliers = 0
    if ref_orb is not None and ref_orb.keypoint_count >= cfg.min_keypoints_required:
        query_orb = extract_orb_features(query_prep.clahe_gray_array, max_features=cfg.max_features)
        orb_res = match_and_verify_ransac(query_orb, ref_orb, ref_hw, cfg)
        orb_match_count = orb_res.candidate_matches
        orb_inliers = orb_res.inlier_count
        algos.append("ORB")

    # 5. Deep visual similarity: DINOv2
    dino_sim: float | None = None
    if enable_dinov2 and ref_dinov2 is not None:
        emb = embedder or get_dinov2_embedder()
        q_vec = emb.extract_embedding(query_prep.rgb_array)
        if q_vec is not None:
            dino_sim = round(cosine_similarity(q_vec, ref_dinov2), 4)
            algos.append("DINOv2")

    # 6. Conservative hybrid decision rules
    if sift_res.insufficient_features:
        status = "UNCERTAIN"
        explanation = (
            f"Insufficient local texture keypoints for geometric verification ({sift_res.reason}). "
            "Provisional thresholds cannot confirm or reject identity."
        )
        action = "Capture a closer photograph showing clear thread/weave texture or a distinctive border motif."
    elif (
        sift_res.homography_valid
        and sift_res.inlier_count >= cfg.match_min_inliers
        and sift_res.inlier_ratio >= cfg.match_min_inlier_ratio
        and sift_res.spatial_coverage >= cfg.match_min_spatial_coverage
        and (dino_sim is None or dino_sim >= cfg.match_min_dinov2_similarity)
    ):
        status = "MATCH"
        dino_note = f", DINOv2 cosine={dino_sim:.3f}" if dino_sim is not None else " (DINOv2 unavailable)"
        explanation = (
            f"Geometrically consistent local match verified via SIFT+RANSAC "
            f"({sift_res.inlier_count} inliers/{sift_res.candidate_matches} candidates, "
            f"ratio={sift_res.inlier_ratio:.2f}, coverage={sift_res.spatial_coverage:.2f}{dino_note}). "
            "Note: Visual match indicates consistent cloth texture/region under provisional prototype thresholds; "
            "it does not independently certify handloom origin or GI status."
        )
        action = "Proceed to artisan/buyer review; record delivery evidence."
    elif sift_res.inlier_count >= cfg.uncertain_min_inliers or (
        dino_sim is not None and dino_sim >= cfg.uncertain_min_dinov2_similarity
    ):
        status = "UNCERTAIN"
        if dino_sim is not None and dino_sim >= cfg.uncertain_min_dinov2_similarity and not (
            sift_res.homography_valid and sift_res.inlier_count >= cfg.match_min_inliers
        ):
            explanation = (
                f"High deep visual similarity (DINOv2={dino_sim:.3f}) without sufficient consistent local geometry "
                f"(SIFT RANSAC inliers={sift_res.inlier_count}, valid={sift_res.homography_valid}, "
                f"coverage={sift_res.spatial_coverage:.2f}). Another piece of a similar design cannot be ruled out."
            )
        else:
            explanation = (
                f"Partial geometric evidence ({sift_res.reason}, ORB inliers={orb_inliers}) is below provisional MATCH thresholds."
            )
        action = "Needs human review or retake a clearer photograph matching the exact registered border/motif region."
    else:
        status = "MISMATCH"
        dino_note = f", DINOv2={dino_sim:.3f}" if dino_sim is not None else ""
        explanation = (
            f"Neither local geometric verification ({sift_res.inlier_count} RANSAC inliers/{sift_res.candidate_matches} candidates, "
            f"ratio={sift_res.inlier_ratio:.2f}) nor deep similarity{dino_note} supports same-piece consistency."
        )
        action = "Flag mismatch for manual inspection; verify the correct swatch region was photographed."

    viz_saved: Path | None = None
    if visualization_output_path is not None:
        viz_saved = render_match_visualization(
            ref_rgb=ref_rgb,
            query_rgb=query_prep.rgb_array,
            ref_feat=ref_sift,
            query_feat=query_sift,
            match_result=sift_res,
            output_path=visualization_output_path,
            status_label=status,
        )

    return HybridVerificationResult(
        verification_status=status,
        image_quality_status=query_prep.quality_status,
        exact_duplicate=False,
        sift_match_count=sift_res.candidate_matches,
        orb_match_count=orb_match_count,
        ransac_inlier_count=sift_res.inlier_count,
        ransac_inlier_ratio=sift_res.inlier_ratio,
        spatial_coverage=sift_res.spatial_coverage,
        homography_valid=sift_res.homography_valid,
        dinov2_similarity=dino_sim,
        algorithms_used=algos,
        decision_explanation=explanation,
        recommended_next_action=action,
        visualization_path=viz_saved,
        processing_time_ms=int((time.perf_counter() - t0) * 1000),
    )
