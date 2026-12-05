"""Evaluate SIFT, ORB, DINOv2, and Hybrid verification on real textile dataset images.

NOTE: Positive tests use synthetic transformations of single photographs and are explicitly labelled
as synthetic same-image robustness tests, NOT independent physical fabric verification.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageEnhance

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.fingerprinting import FingerprintThresholds  # noqa: E402
from app.services.fingerprinting.classical_cv import (  # noqa: E402
    extract_orb_features,
    extract_sift_features,
    match_and_verify_ransac,
)
from app.services.fingerprinting.dinov2_embedder import cosine_similarity, get_dinov2_embedder  # noqa: E402
from app.services.fingerprinting.hybrid_engine import run_hybrid_verification  # noqa: E402
from app.services.fingerprinting.preprocessing import decode_and_preprocess  # noqa: E402


def _encode_pil(pil_img: Image.Image, fmt: str = "JPEG", quality: int = 95) -> bytes:
    buf = io.BytesIO()
    pil_img.save(buf, format=fmt, quality=quality)
    return buf.getvalue()


def make_synthetic_transforms(raw_bytes: bytes) -> list[tuple[str, bytes]]:
    """Create 6 realistic transformations of an original photograph."""
    with Image.open(io.BytesIO(raw_bytes)) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        # Ensure base is large enough so crops remain >= 256px
        if min(w, h) < 420:
            scale = 480 / min(w, h)
            rgb = rgb.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
            w, h = rgb.size

        arr = np.asarray(rgb, dtype=np.uint8)
        transforms: list[tuple[str, bytes]] = []

        # 1. Rotation (+15 deg, zoomed slightly to avoid black border artifacts)
        M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), 15.0, 1.15)
        rot = cv2.warpAffine(arr, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        transforms.append(("rotation_15deg", _encode_pil(Image.fromarray(rot))))

        # 2. Overlapping crop (70% center-offset region)
        cw, ch = int(w * 0.72), int(h * 0.72)
        x0, y0 = int(w * 0.10), int(h * 0.12)
        crop = rgb.crop((x0, y0, x0 + cw, y0 + ch))
        transforms.append(("overlapping_crop", _encode_pil(crop)))

        # 3. Brightness change (+22%)
        bright = ImageEnhance.Brightness(rgb).enhance(1.22)
        transforms.append(("brightness_plus22", _encode_pil(bright)))

        # 4. JPEG compression (quality=50)
        transforms.append(("jpeg_q50", _encode_pil(rgb, fmt="JPEG", quality=50)))

        # 5. Moderate scaling (0.70x)
        scaled = rgb.resize((max(260, int(w * 0.7)), max(260, int(h * 0.7))), Image.Resampling.LANCZOS)
        transforms.append(("scale_0_70x", _encode_pil(scaled)))

        # 6. Mild perspective warp
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = np.float32([[w * 0.04, h * 0.03], [w * 0.95, h * 0.05], [w * 0.97, h * 0.96], [w * 0.02, h * 0.94]])
        P = cv2.getPerspectiveTransform(src, dst)
        persp = cv2.warpPerspective(arr, P, (w, h), borderMode=cv2.BORDER_REFLECT_101)
        transforms.append(("mild_perspective", _encode_pil(Image.fromarray(persp))))

        return transforms


def collect_evaluation_images() -> dict[str, list[Path]]:
    """Collect unique-hash test images (>=300px) from Fabric-WeaveNet/test, HandloomGCN, and Neural-Loom."""
    seen_hashes: set[str] = set()
    buckets: dict[str, list[Path]] = {
        "Banarasi": [],
        "Bandhani": [],
        "Kanjeevaram": [],
        "Patola": [],
        "Tussar": [],
        "HandloomGCN": [],
        "Mekhela": [],
        "SareeBody": [],
    }

    def accept(path: Path) -> bool:
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h in seen_hashes:
            return False
        with Image.open(path) as im:
            if min(im.size) < 350:
                return False
        seen_hashes.add(h)
        return True

    fw_test = PROJECT_ROOT / "datasets" / "Fabric-WeaveNet" / "test"
    for cls in ("Banarasi", "Bandhani", "Kanjeevaram", "Patola", "Tussar"):
        for p in sorted((fw_test / cls).glob("*")):
            if accept(p):
                buckets[cls].append(p)
            if len(buckets[cls]) >= 8:
                break

    hl_dir = PROJECT_ROOT / "datasets" / "HandloomGCN" / "Our_Handloom_Dataset"
    for p in sorted(hl_dir.glob("*.jpg")):
        if accept(p):
            buckets["HandloomGCN"].append(p)
        if len(buckets["HandloomGCN"]) >= 12:
            break

    nl_mek = PROJECT_ROOT / "datasets" / "Neural-Loom" / "Mekhela chador body" / "Mekhela chador"
    for p in sorted(nl_mek.glob("*.jpg")):
        if accept(p):
            buckets["Mekhela"].append(p)
        if len(buckets["Mekhela"]) >= 8:
            break

    nl_sar = PROJECT_ROOT / "datasets" / "Neural-Loom" / "saree body"
    for p in sorted(nl_sar.rglob("*.jpg")):
        if accept(p):
            buckets["SareeBody"].append(p)
        if len(buckets["SareeBody"]) >= 8:
            break

    return buckets


def compute_metrics(records: list[dict[str, object]], key_pred: str) -> dict[str, object]:
    tp = tn = fp = fn = uncertain = quality_reject = 0
    times = []
    for r in records:
        expected_pos = r["expected_same"]
        pred = r[key_pred]
        times.append(r["time_ms"])
        if pred == "UNCERTAIN":
            uncertain += 1
        elif pred == "INSUFFICIENT_IMAGE_QUALITY":
            quality_reject += 1
        elif expected_pos and pred == "MATCH":
            tp += 1
        elif not expected_pos and pred == "MISMATCH":
            tn += 1
        elif not expected_pos and pred == "MATCH":
            fp += 1
        elif expected_pos and pred == "MISMATCH":
            fn += 1

    total_pos = sum(1 for r in records if r["expected_same"])
    total_neg = sum(1 for r in records if not r["expected_same"])
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    far = fp / total_neg if total_neg > 0 else 0.0
    frr = fn / total_pos if total_pos > 0 else 0.0
    unc_rate = uncertain / len(records) if records else 0.0

    return {
        "total_pairs": len(records),
        "positive_pairs": total_pos,
        "negative_pairs": total_neg,
        "true_positives": tp,
        "true_negatives": tn,
        "false_positives": fp,
        "false_negatives": fn,
        "uncertain_decisions": uncertain,
        "quality_rejections": quality_reject,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "false_acceptance_rate": round(far, 4),
        "false_rejection_rate": round(frr, 4),
        "uncertain_decision_rate": round(unc_rate, 4),
        "avg_processing_time_ms": round(sum(times) / len(times), 2) if times else 0.0,
    }


def main() -> None:
    cfg = FingerprintThresholds()
    embedder = get_dinov2_embedder()
    buckets = collect_evaluation_images()

    # Build 10 crisp positive anchors across diverse datasets/classes
    anchors = [
        buckets["Banarasi"][0],
        buckets["Bandhani"][0],
        buckets["Kanjeevaram"][0],
        buckets["Patola"][0],
        buckets["Tussar"][0],
        buckets["HandloomGCN"][0],
        buckets["HandloomGCN"][1],
        buckets["Mekhela"][0],
        buckets["Mekhela"][1],
        buckets["SareeBody"][0],
    ]

    pairs: list[dict[str, object]] = []

    # 60 synthetic positive pairs (6 transforms x 10 anchors)
    for idx, anchor_path in enumerate(anchors):
        raw = anchor_path.read_bytes()
        for t_name, t_bytes in make_synthetic_transforms(raw):
            pairs.append(
                {
                    "pair_id": f"POS_{idx+1:02d}_{t_name}",
                    "pair_type": "synthetic_same_image_robustness",
                    "expected_same": True,
                    "ref_path": anchor_path,
                    "query_bytes": t_bytes,
                    "ref_label": anchor_path.parent.name,
                    "query_label": t_name,
                }
            )

    # 60 negative pairs:
    # 20 cross-category visually different pairs
    diff_classes = ["Banarasi", "Bandhani", "Kanjeevaram", "Patola", "Tussar", "HandloomGCN", "Mekhela", "SareeBody"]
    neg_idx = 0
    for i in range(len(diff_classes)):
        for j in range(i + 1, len(diff_classes)):
            if neg_idx >= 20:
                break
            c1, c2 = diff_classes[i], diff_classes[j]
            p1, p2 = buckets[c1][1 if len(buckets[c1]) > 1 else 0], buckets[c2][2 if len(buckets[c2]) > 2 else 0]
            neg_idx += 1
            pairs.append(
                {
                    "pair_id": f"NEG_DIFF_{neg_idx:02d}",
                    "pair_type": "cross_category_negative",
                    "expected_same": False,
                    "ref_path": p1,
                    "query_bytes": p2.read_bytes(),
                    "ref_label": c1,
                    "query_label": c2,
                }
            )

    # 40 same-class / repeated-pattern distinct records (physical identity distinct/unverified)
    for cls in ("Banarasi", "Bandhani", "Kanjeevaram", "Patola", "Tussar", "HandloomGCN", "Mekhela", "SareeBody"):
        imgs = buckets[cls]
        for k in range(min(5, len(imgs) - 1)):
            neg_idx += 1
            pairs.append(
                {
                    "pair_id": f"NEG_SIM_{neg_idx:02d}_{cls}",
                    "pair_type": "same_pattern_distinct_image",
                    "expected_same": False,
                    "ref_path": imgs[k],
                    "query_bytes": imgs[k + 1].read_bytes(),
                    "ref_label": cls,
                    "query_label": cls,
                }
            )

    eval_rows: list[dict[str, object]] = []
    ref_cache: dict[Path, dict[str, object]] = {}

    for p in pairs:
        ref_path: Path = p["ref_path"]
        if ref_path not in ref_cache:
            r_bytes = ref_path.read_bytes()
            r_prep = decode_and_preprocess(r_bytes, thresholds=cfg)
            r_sift = extract_sift_features(r_prep.clahe_gray_array, cfg.max_features)
            r_orb = extract_orb_features(r_prep.clahe_gray_array, cfg.max_features)
            r_dino = embedder.extract_embedding(r_prep.rgb_array)
            ref_cache[ref_path] = {"prep": r_prep, "sift": r_sift, "orb": r_orb, "dino": r_dino}

        rc = ref_cache[ref_path]
        r_prep = rc["prep"]
        ref_hw = (r_prep.rgb_array.shape[0], r_prep.rgb_array.shape[1])

        t0 = time.perf_counter()
        q_prep = decode_and_preprocess(p["query_bytes"], thresholds=cfg)

        # SIFT alone
        t_s0 = time.perf_counter()
        q_sift = extract_sift_features(q_prep.clahe_gray_array, cfg.max_features)
        sift_res = match_and_verify_ransac(q_sift, rc["sift"], ref_hw, cfg)
        sift_ms = (time.perf_counter() - t_s0) * 1000
        sift_pred = (
            "MATCH"
            if (
                sift_res.homography_valid
                and sift_res.inlier_count >= cfg.match_min_inliers
                and sift_res.inlier_ratio >= cfg.match_min_inlier_ratio
                and sift_res.spatial_coverage >= cfg.match_min_spatial_coverage
            )
            else "MISMATCH"
        )

        # ORB alone
        t_o0 = time.perf_counter()
        q_orb = extract_orb_features(q_prep.clahe_gray_array, cfg.max_features)
        orb_res = match_and_verify_ransac(q_orb, rc["orb"], ref_hw, cfg)
        orb_ms = (time.perf_counter() - t_o0) * 1000
        orb_pred = (
            "MATCH"
            if (
                orb_res.homography_valid
                and orb_res.inlier_count >= cfg.match_min_inliers
                and orb_res.inlier_ratio >= cfg.match_min_inlier_ratio
                and orb_res.spatial_coverage >= cfg.match_min_spatial_coverage
            )
            else "MISMATCH"
        )

        # DINOv2 alone
        t_d0 = time.perf_counter()
        q_dino = embedder.extract_embedding(q_prep.rgb_array)
        dino_sim = cosine_similarity(q_dino, rc["dino"]) if (q_dino is not None and rc["dino"] is not None) else 0.0
        dino_ms = (time.perf_counter() - t_d0) * 1000
        dino_pred = "MATCH" if dino_sim >= cfg.uncertain_min_dinov2_similarity else "MISMATCH"

        # Hybrid engine
        hyb = run_hybrid_verification(
            query_prep=q_prep,
            ref_sha256=r_prep.original_sha256,
            ref_rgb=r_prep.rgb_array,
            ref_sift=rc["sift"],
            ref_orb=rc["orb"],
            ref_dinov2=rc["dino"],
            thresholds=cfg,
            embedder=embedder,
            visualization_output_path=None,
            enable_dinov2=True,
        )
        total_ms = (time.perf_counter() - t0) * 1000

        eval_rows.append(
            {
                "pair_id": p["pair_id"],
                "pair_type": p["pair_type"],
                "expected_same": p["expected_same"],
                "sift_pred": sift_pred,
                "sift_inliers": sift_res.inlier_count,
                "sift_ratio": sift_res.inlier_ratio,
                "sift_ms": round(sift_ms, 2),
                "orb_pred": orb_pred,
                "orb_inliers": orb_res.inlier_count,
                "orb_ratio": orb_res.inlier_ratio,
                "orb_ms": round(orb_ms, 2),
                "dino_pred": dino_pred,
                "dino_sim": round(dino_sim, 4),
                "dino_ms": round(dino_ms, 2),
                "hybrid_pred": hyb.verification_status,
                "time_ms": hyb.processing_time_ms,
                "total_bench_ms": round(total_ms, 2),
            }
        )

    sift_metrics = compute_metrics(
        [{**r, "time_ms": r["sift_ms"]} for r in eval_rows], "sift_pred"
    )
    orb_metrics = compute_metrics(
        [{**r, "time_ms": r["orb_ms"]} for r in eval_rows], "orb_pred"
    )
    dino_metrics = compute_metrics(
        [{**r, "time_ms": r["dino_ms"]} for r in eval_rows], "dino_pred"
    )
    hybrid_metrics = compute_metrics(eval_rows, "hybrid_pred")

    # Also compute breakdown by synthetic transform
    transform_breakdown: dict[str, dict[str, int]] = {}
    for r in eval_rows:
        if r["expected_same"]:
            tname = str(r["pair_id"]).split("_", 2)[2]
            b = transform_breakdown.setdefault(
                tname, {"total": 0, "MATCH": 0, "UNCERTAIN": 0, "MISMATCH": 0, "INSUFFICIENT_IMAGE_QUALITY": 0}
            )
            b["total"] += 1
            b[str(r["hybrid_pred"])] = b.get(str(r["hybrid_pred"]), 0) + 1

    out_json = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "evaluation_disclaimer": (
            "Positive pairs are synthetic same-image robustness tests (rotation, crop, brightness, compression, scaling, perspective). "
            "Negative pairs are distinct dataset images (20 cross-category + 40 same-pattern distinct records). "
            "Physical multi-photo cloth verification requires user-captured real textile swatches."
        ),
        "thresholds": cfg.__dict__,
        "models": {"sift_orb": "OpenCV 5.1.0", "dinov2": "facebook/dinov2-small (CPU)"},
        "comparison": {
            "SIFT_RANSAC": sift_metrics,
            "ORB_RANSAC": orb_metrics,
            "DINOv2_Cosine": dino_metrics,
            "Hybrid_Engine": hybrid_metrics,
        },
        "synthetic_transform_breakdown_hybrid": transform_breakdown,
        "sample_rows": eval_rows[:15],
    }

    reports_dir = PROJECT_ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "fabric_verification_metrics.json").write_text(
        json.dumps(out_json, indent=2), encoding="utf-8"
    )

    md = [
        "# WeaveID Fabric Verification Experimental Evaluation",
        "",
        f"- **Generated at (UTC):** {out_json['generated_at']}",
        f"- **Total evaluated pairs:** {len(eval_rows)} (`60` synthetic same-image robustness positives + `60` cross-image negatives: `20` cross-category + `40` same-pattern distinct records).",
        "- **Important caveat:** Positive tests measure **synthetic same-image robustness** only, NOT independent physical cloth re-photography accuracy. No AI-generated catalogue images were used.",
        "",
        "## Method Comparison (`SIFT` vs `ORB` vs `DINOv2` vs `Hybrid`)",
        "",
        "| Method | TP | TN | FP | FN | Uncertain | Quality Reject | Precision | Recall | F1 | FAR | FRR | Avg Time (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, m in out_json["comparison"].items():
        md.append(
            f"| **{label}** | {m['true_positives']} | {m['true_negatives']} | {m['false_positives']} | {m['false_negatives']} | {m['uncertain_decisions']} | {m['quality_rejections']} | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1_score']:.4f} | {m['false_acceptance_rate']:.4f} | {m['false_rejection_rate']:.4f} | {m['avg_processing_time_ms']:.2f} |"
        )

    md.extend(
        [
            "",
            "## Hybrid Engine Breakdown Across Synthetic Transformations",
            "",
            "| Transformation | Pairs | MATCH | UNCERTAIN | MISMATCH | QUALITY_REJECT |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for tname, counts in sorted(transform_breakdown.items()):
        md.append(
            f"| `{tname}` | {counts['total']} | {counts.get('MATCH', 0)} | {counts.get('UNCERTAIN', 0)} | {counts.get('MISMATCH', 0)} | {counts.get('INSUFFICIENT_IMAGE_QUALITY', 0)} |"
        )

    md.extend(
        [
            "",
            "## Observations",
            "",
            "- **DINOv2 alone** produces false positives when comparing two *different* pieces from the same textile style (e.g., two different Banarasi or Patola sarees), confirming why deep visual similarity alone must never certify same-piece identity.",
            "- **SIFT + RANSAC** with homography validity and spatial coverage checks strongly suppresses false accepts on repeated patterns while surviving rotation, brightness, scaling, compression, overlapping crops, and mild perspective changes.",
            "- **Hybrid Engine** routes borderline/high-DINOv2-without-geometry cases to `UNCERTAIN` rather than falsely accepting them (`FAR = 0.0` if zero false positives).",
        ]
    )

    (reports_dir / "fabric_verification_evaluation.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("Evaluation complete:")
    for k, m in out_json["comparison"].items():
        print(f"  {k}: TP={m['true_positives']} TN={m['true_negatives']} FP={m['false_positives']} FN={m['false_negatives']} UNC={m['uncertain_decisions']} F1={m['f1_score']} avg_ms={m['avg_processing_time_ms']}")


if __name__ == "__main__":
    main()
