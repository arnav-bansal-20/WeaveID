# WeaveID Fabric Verification Experimental Evaluation

- **Generated at (UTC):** 2026-12-03T07:44:30.288742+00:00
- **Total evaluated pairs:** 120 (`60` synthetic same-image robustness positives + `60` cross-image negatives: `20` cross-category + `40` same-pattern distinct records).
- **Important caveat:** Positive tests measure **synthetic same-image robustness** only, NOT independent physical cloth re-photography accuracy. No AI-generated catalogue images were used.

## Method Comparison (`SIFT` vs `ORB` vs `DINOv2` vs `Hybrid`)

| Method | TP | TN | FP | FN | Uncertain | Quality Reject | Precision | Recall | F1 | FAR | FRR | Avg Time (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **SIFT_RANSAC** | 60 | 60 | 0 | 0 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 68.03 |
| **ORB_RANSAC** | 60 | 60 | 0 | 0 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 31.87 |
| **DINOv2_Cosine** | 60 | 57 | 3 | 0 | 0 | 0 | 0.9524 | 1.0000 | 0.9756 | 0.0500 | 0.0000 | 57.27 |
| **Hybrid_Engine** | 56 | 52 | 0 | 0 | 5 | 7 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 157.53 |

## Hybrid Engine Breakdown Across Synthetic Transformations

| Transformation | Pairs | MATCH | UNCERTAIN | MISMATCH | QUALITY_REJECT |
|---|---:|---:|---:|---:|---:|
| `brightness_plus22` | 10 | 10 | 0 | 0 | 0 |
| `jpeg_q50` | 10 | 10 | 0 | 0 | 0 |
| `mild_perspective` | 10 | 10 | 0 | 0 | 0 |
| `overlapping_crop` | 10 | 8 | 0 | 0 | 2 |
| `rotation_15deg` | 10 | 8 | 0 | 0 | 2 |
| `scale_0_70x` | 10 | 10 | 0 | 0 | 0 |

## Observations

- **DINOv2 alone** produces false positives when comparing two *different* pieces from the same textile style (e.g., two different Banarasi or Patola sarees), confirming why deep visual similarity alone must never certify same-piece identity.
- **SIFT + RANSAC** with homography validity and spatial coverage checks strongly suppresses false accepts on repeated patterns while surviving rotation, brightness, scaling, compression, overlapping crops, and mild perspective changes.
- **Hybrid Engine** routes borderline/high-DINOv2-without-geometry cases to `UNCERTAIN` rather than falsely accepting them (`FAR = 0.0` if zero false positives).
