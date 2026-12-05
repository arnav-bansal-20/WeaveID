"""Classical computer vision pipeline: SIFT, ORB, KNN + Lowe's ratio test, RANSAC, and match visualization."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from app.services.fingerprinting import FingerprintThresholds


@dataclass
class ExtractedFeatures:
    method: str  # "SIFT" | "ORB"
    keypoint_count: int
    keypoints_xy: np.ndarray  # shape (N, 2) float32
    keypoints_size: np.ndarray  # shape (N,) float32
    keypoints_angle: np.ndarray  # shape (N,) float32
    descriptors: np.ndarray  # float32 (N, 128) for SIFT, uint8 (N, 32) for ORB


@dataclass
class ClassicalMatchResult:
    method: str
    candidate_matches: int
    inlier_count: int
    inlier_ratio: float
    spatial_coverage: float
    homography_valid: bool
    insufficient_features: bool
    inlier_pairs: list[tuple[int, int]]  # (query_idx, train_idx)
    good_matches: list[cv2.DMatch]
    reason: str


def extract_sift_features(clahe_gray: np.ndarray, max_features: int = 2000) -> ExtractedFeatures:
    sift = cv2.SIFT_create(nfeatures=max_features)
    kps, desc = sift.detectAndCompute(clahe_gray, None)
    if not kps or desc is None:
        return ExtractedFeatures(
            method="SIFT",
            keypoint_count=0,
            keypoints_xy=np.zeros((0, 2), dtype=np.float32),
            keypoints_size=np.zeros((0,), dtype=np.float32),
            keypoints_angle=np.zeros((0,), dtype=np.float32),
            descriptors=np.zeros((0, 128), dtype=np.float32),
        )
    return ExtractedFeatures(
        method="SIFT",
        keypoint_count=len(kps),
        keypoints_xy=np.array([kp.pt for kp in kps], dtype=np.float32),
        keypoints_size=np.array([kp.size for kp in kps], dtype=np.float32),
        keypoints_angle=np.array([kp.angle for kp in kps], dtype=np.float32),
        descriptors=np.asarray(desc, dtype=np.float32),
    )


def extract_orb_features(clahe_gray: np.ndarray, max_features: int = 2000) -> ExtractedFeatures:
    orb = cv2.ORB_create(nfeatures=max_features)
    kps, desc = orb.detectAndCompute(clahe_gray, None)
    if not kps or desc is None:
        return ExtractedFeatures(
            method="ORB",
            keypoint_count=0,
            keypoints_xy=np.zeros((0, 2), dtype=np.float32),
            keypoints_size=np.zeros((0,), dtype=np.float32),
            keypoints_angle=np.zeros((0,), dtype=np.float32),
            descriptors=np.zeros((0, 32), dtype=np.uint8),
        )
    return ExtractedFeatures(
        method="ORB",
        keypoint_count=len(kps),
        keypoints_xy=np.array([kp.pt for kp in kps], dtype=np.float32),
        keypoints_size=np.array([kp.size for kp in kps], dtype=np.float32),
        keypoints_angle=np.array([kp.angle for kp in kps], dtype=np.float32),
        descriptors=np.asarray(desc, dtype=np.uint8),
    )


def save_features_npz(features: ExtractedFeatures, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        method=np.array([features.method]),
        keypoints_xy=features.keypoints_xy,
        keypoints_size=features.keypoints_size,
        keypoints_angle=features.keypoints_angle,
        descriptors=features.descriptors,
    )


def load_features_npz(path: Path) -> ExtractedFeatures:
    with np.load(path, allow_pickle=False) as data:
        method = str(data["method"][0])
        xy = np.asarray(data["keypoints_xy"], dtype=np.float32)
        return ExtractedFeatures(
            method=method,
            keypoint_count=int(xy.shape[0]),
            keypoints_xy=xy,
            keypoints_size=np.asarray(data["keypoints_size"], dtype=np.float32),
            keypoints_angle=np.asarray(data["keypoints_angle"], dtype=np.float32),
            descriptors=data["descriptors"],
        )


def _is_valid_homography(H: np.ndarray | None, ref_shape: tuple[int, int]) -> bool:
    """Reject collapsed, mirrored, or severely distorted homographies."""
    if H is None or H.shape != (3, 3):
        return False
    if not np.all(np.isfinite(H)):
        return False
    top_left = H[:2, :2]
    det = float(np.linalg.det(top_left))
    if det <= 0.1 or det >= 10.0:
        return False
    singular_vals = np.linalg.svd(top_left, compute_uv=False)
    if singular_vals.min() < 1e-4:
        return False
    if (singular_vals.max() / singular_vals.min()) > 5.0:
        return False
    # Check projected image corners don't twist or collapse
    h, w = ref_shape
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=np.float32).reshape(-1, 1, 2)
    projected = cv2.perspectiveTransform(corners, H).reshape(-1, 2)
    if not np.all(np.isfinite(projected)):
        return False
    area = abs(cv2.contourArea(projected.astype(np.float32)))
    orig_area = float(w * h)
    if orig_area <= 0 or area < 0.05 * orig_area or area > 20.0 * orig_area:
        return False
    return True


def _compute_spatial_coverage(points_xy: np.ndarray, image_shape: tuple[int, int]) -> float:
    """Fraction of image area spanned by matched inlier bounding box (guards against clustered repeat false matches)."""
    if points_xy.shape[0] < 3:
        return 0.0
    h, w = image_shape
    if h <= 0 or w <= 0:
        return 0.0
    min_x, min_y = points_xy.min(axis=0)
    max_x, max_y = points_xy.max(axis=0)
    box_area = float(max(0.0, max_x - min_x) * max(0.0, max_y - min_y))
    return round(min(1.0, box_area / float(w * h)), 4)


def match_and_verify_ransac(
    query_feat: ExtractedFeatures,
    ref_feat: ExtractedFeatures,
    ref_shape: tuple[int, int],
    thresholds: FingerprintThresholds | None = None,
) -> ClassicalMatchResult:
    """Match descriptors using method-appropriate metric (L2 for SIFT, Hamming for ORB) + RANSAC."""
    cfg = thresholds or FingerprintThresholds()
    if query_feat.method != ref_feat.method:
        raise ValueError(f"Cannot match {query_feat.method} descriptors against {ref_feat.method}")

    method = query_feat.method
    if (
        query_feat.keypoint_count < cfg.min_keypoints_required
        or ref_feat.keypoint_count < cfg.min_keypoints_required
    ):
        return ClassicalMatchResult(
            method=method,
            candidate_matches=0,
            inlier_count=0,
            inlier_ratio=0.0,
            spatial_coverage=0.0,
            homography_valid=False,
            insufficient_features=True,
            inlier_pairs=[],
            good_matches=[],
            reason=(
                f"Insufficient {method} keypoints "
                f"(query={query_feat.keypoint_count}, ref={ref_feat.keypoint_count}, min={cfg.min_keypoints_required})."
            ),
        )

    if method == "SIFT":
        matcher = cv2.BFMatcher(cv2.NORM_L2, crossCheck=False)
        ratio = cfg.sift_lowe_ratio
    elif method == "ORB":
        matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        ratio = cfg.orb_lowe_ratio
    else:
        raise ValueError(f"Unsupported feature method: {method}")

    knn = matcher.knnMatch(query_feat.descriptors, ref_feat.descriptors, k=2)
    good: list[cv2.DMatch] = []
    for pair in knn:
        if len(pair) == 2:
            m, n = pair
            if m.distance < ratio * n.distance:
                good.append(m)

    candidate_count = len(good)
    if candidate_count < cfg.min_good_matches_for_ransac:
        return ClassicalMatchResult(
            method=method,
            candidate_matches=candidate_count,
            inlier_count=0,
            inlier_ratio=0.0,
            spatial_coverage=0.0,
            homography_valid=False,
            insufficient_features=False,
            inlier_pairs=[],
            good_matches=good,
            reason=f"Only {candidate_count} {method} candidate matches passed Lowe's ratio test (< {cfg.min_good_matches_for_ransac}).",
        )

    src_pts = np.float32([query_feat.keypoints_xy[m.queryIdx] for m in good]).reshape(-1, 1, 2)
    dst_pts = np.float32([ref_feat.keypoints_xy[m.trainIdx] for m in good]).reshape(-1, 1, 2)

    H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, cfg.ransac_reproj_threshold)
    if mask is None:
        return ClassicalMatchResult(
            method=method,
            candidate_matches=candidate_count,
            inlier_count=0,
            inlier_ratio=0.0,
            spatial_coverage=0.0,
            homography_valid=False,
            insufficient_features=False,
            inlier_pairs=[],
            good_matches=good,
            reason=f"{method} RANSAC failed to estimate a geometric transformation.",
        )

    inlier_mask = mask.ravel().astype(bool)
    inlier_matches = [m for m, ok in zip(good, inlier_mask) if ok]
    inlier_count = len(inlier_matches)
    inlier_ratio = round(inlier_count / float(candidate_count), 4) if candidate_count > 0 else 0.0

    inlier_ref_pts = np.array([ref_feat.keypoints_xy[m.trainIdx] for m in inlier_matches], dtype=np.float32)
    spatial_coverage = _compute_spatial_coverage(inlier_ref_pts, ref_shape)
    homography_valid = _is_valid_homography(H, ref_shape)

    inlier_pairs = [(m.queryIdx, m.trainIdx) for m in inlier_matches]
    reason = (
        f"{method}: {inlier_count}/{candidate_count} RANSAC inliers "
        f"(ratio={inlier_ratio:.2f}, coverage={spatial_coverage:.2f}, homography_valid={homography_valid})."
    )
    return ClassicalMatchResult(
        method=method,
        candidate_matches=candidate_count,
        inlier_count=inlier_count,
        inlier_ratio=inlier_ratio,
        spatial_coverage=spatial_coverage,
        homography_valid=homography_valid,
        insufficient_features=False,
        inlier_pairs=inlier_pairs,
        good_matches=good,
        reason=reason,
    )


def render_match_visualization(
    ref_rgb: np.ndarray,
    query_rgb: np.ndarray,
    ref_feat: ExtractedFeatures,
    query_feat: ExtractedFeatures,
    match_result: ClassicalMatchResult,
    output_path: Path,
    status_label: str,
) -> Path:
    """Create a side-by-side visualization showing candidate matches (gray) and RANSAC inliers (green)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    ref_bgr = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2BGR)
    qry_bgr = cv2.cvtColor(query_rgb, cv2.COLOR_RGB2BGR)

    h1, w1 = ref_bgr.shape[:2]
    h2, w2 = qry_bgr.shape[:2]
    target_h = max(h1, h2)
    canvas = np.full((target_h + 44, w1 + w2 + 12, 3), 245, dtype=np.uint8)
    canvas[44 : 44 + h1, :w1] = ref_bgr
    canvas[44 : 44 + h2, w1 + 12 : w1 + 12 + w2] = qry_bgr

    inlier_set = set(match_result.inlier_pairs)
    # Draw non-inlier candidate matches softly first
    for m in match_result.good_matches[:120]:
        if (m.queryIdx, m.trainIdx) in inlier_set:
            continue
        rx, ry = ref_feat.keypoints_xy[m.trainIdx]
        qx, qy = query_feat.keypoints_xy[m.queryIdx]
        p1 = (int(round(rx)), int(round(ry)) + 44)
        p2 = (int(round(qx)) + w1 + 12, int(round(qy)) + 44)
        cv2.line(canvas, p1, p2, (190, 190, 210), 1, cv2.LINE_AA)

    # Draw accepted RANSAC inliers prominently in green
    for q_idx, r_idx in match_result.inlier_pairs[:120]:
        rx, ry = ref_feat.keypoints_xy[r_idx]
        qx, qy = query_feat.keypoints_xy[q_idx]
        p1 = (int(round(rx)), int(round(ry)) + 44)
        p2 = (int(round(qx)) + w1 + 12, int(round(qy)) + 44)
        cv2.circle(canvas, p1, 4, (34, 150, 58), -1, cv2.LINE_AA)
        cv2.circle(canvas, p2, 4, (34, 150, 58), -1, cv2.LINE_AA)
        cv2.line(canvas, p1, p2, (34, 180, 75), 1, cv2.LINE_AA)

    header = (
        f"{status_label} | {match_result.method}: inliers={match_result.inlier_count}/{match_result.candidate_matches} "
        f"(ratio={match_result.inlier_ratio:.2f}, cov={match_result.spatial_coverage:.2f})"
    )
    cv2.putText(canvas, header, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (25, 25, 25), 1, cv2.LINE_AA)
    cv2.imwrite(str(output_path), canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    return output_path
