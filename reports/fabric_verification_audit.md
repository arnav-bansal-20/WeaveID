# WeaveID Fabric Verification & Computer Vision Audit

## Runtime Verification Engine Check
- **DINOv2 (`facebook/dinov2-small`):** Actually loaded (`dinov2_loaded=True`), 384-D cosine similarity executed.
- **Vector Index:** Real `faiss-cpu` active (`vector_index_backend=faiss-cpu`).
- **Local Descriptors & Geometry:** OpenCV `SIFT`, `ORB`, Lowe's ratio test, `RANSAC` homography & spatial feature coverage all verified executing inside `POST /api/fingerprints/{id}/verify`.

## Live Audit Verification Test Results (Real Dataset Textile Photos)

| Test Case | Outcome | Quality Gate | SIFT | ORB | RANSAC Inliers | DINOv2 Sim | Algorithms Used |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `exact_duplicate` | `POSSIBLE_REUSED_IMAGE` | `OK` | None | None | None | None | SHA-256, QualityGate |
| `rotated_15` | `MATCH` | `OK` | 1125 | 730 | 1117 | 0.9399 | SHA-256, QualityGate, SIFT, RANSAC, ORB, DINOv2 |
| `cropped` | `MATCH` | `OK` | 633 | 703 | 621 | 0.9884 | SHA-256, QualityGate, SIFT, RANSAC, ORB, DINOv2 |
| `brightness_plus22` | `MATCH` | `OK` | 1620 | 1604 | 1614 | 0.9986 | SHA-256, QualityGate, SIFT, RANSAC, ORB, DINOv2 |
| `jpeg_q50` | `MATCH` | `OK` | 974 | 1350 | 966 | 0.9976 | SHA-256, QualityGate, SIFT, RANSAC, ORB, DINOv2 |
| `different_textile` | `MISMATCH` | `OK` | 1 | 5 | 0 | 0.128 | SHA-256, QualityGate, SIFT, RANSAC, ORB, DINOv2 |
| `other_handloom` | `MISMATCH` | `OK` | 7 | 29 | 0 | 0.1333 | SHA-256, QualityGate, SIFT, RANSAC, ORB, DINOv2 |
| `low_quality_blur` | `INSUFFICIENT_IMAGE_QUALITY` | `INSUFFICIENT_IMAGE_QUALITY` | None | None | None | None | SHA-256, QualityGate |
| `blank_insufficient_kp` | `INSUFFICIENT_IMAGE_QUALITY` | `INSUFFICIENT_IMAGE_QUALITY` | None | None | None | None | SHA-256, QualityGate |
| `repetitive_grid` | `MISMATCH` | `OK` | 0 | 1 | 0 | 0.0217 | SHA-256, QualityGate, SIFT, RANSAC, ORB, DINOv2 |

## Evaluation Report Review & Limitations
- Prior benchmark ([fabric_verification_metrics.json](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/reports/fabric_verification_metrics.json)): 120 pairs (60 synthetic positive transforms + 60 cross-image negatives) showed `Hybrid_Engine`: TP=56, TN=52, FP=0, FN=0, Uncertain=5, QualityReject=7 (`Precision=1.0`, `Recall=1.0` on non-rejected cases; DINOv2 alone had 3 false positives on same-style pieces).
- **No Data Leakage / No Unsupported Physical Accuracy Claim:** Synthetic positive pairs strictly measure transformation robustness (not two independent camera photos of physical cloth). Physical handloom camera-to-camera field accuracy remains `MANUAL_TEST_REQUIRED`.
- **Governance Guards Confirmed:** `MATCH` never certifies handloom origin or triggers escrow disbursement autonomously; `delivery_service` + `escrow_service` require buyer receipt confirmation, acceptance, and buyer approval.
