# WeaveID — Final Hybrid Fabric Fingerprinting & Dataset Audit Report

## 1. Textile Research Datasets (`11,837` CSV Rows / `11,870` Disk Images)
- `datasets/TextileClass-7`: `6,284` JPG images (material classes; Roboflow 224x224).
- `datasets/Fabric-WeaveNet`: `2,000` images (5 classes x 400).
- `datasets/HandloomGCN`: `3,200` JPG images (300 base + 1,500 cropped + 1,400 augmented).
- `datasets/Neural-Loom`: `386` images on disk (`33` Mekhela chador body + `198` `mekhela_cropped_imgs` + `155` `saree body`; `metadata/dataset_summary.csv` records `353` because `mekhela_cropped_imgs` lists `165`).
- Catalogue illustrations (`batch01`–`batch5` / `assets/clothing/`) are completely isolated from research datasets and verification fingerprints.

## 2. Hybrid CV Engine Live Probe (`PASS`)
- **Active Modules Verified in `.venv`:** OpenCV SIFT (`cv2.SIFT`), ORB (`cv2.ORB`), Lowe's ratio test, RANSAC homography, Pillow quality gate, SHA-256 duplicate check, PyTorch + HuggingFace `facebook/dinov2-small` (`dinov2_available: true`, cached locally), and FAISS `IndexFlatIP` (`vector_backend: "faiss-cpu"` with NumPy cosine fallback).
- **Live Sample Results (`HandloomGCN` ref vs rotated copy vs `Neural-Loom` alternate):**
  - Keypoints extracted: `SIFT = 2000`, `ORB = 1935`.
  - Exact same file: `POSSIBLE_REUSED_IMAGE` (SHA-256 duplicate blocked).
  - 4-degree rotated re-encoded copy: `MATCH` (`736` RANSAC inliers, `dinov2_similarity = 0.9718`), keypoint match visualization generated at `docs_assets/diagrams/sample_match_visualization.png`.
  - Different cloth (`Neural-Loom/saree body`): `MISMATCH` (`dinov2_similarity = 0.5717`).
- **UI & Safety Compliance:** Technical metrics stay hidden under `Show Advanced Details` by default; CV checks visual consistency only (never origin/fiber proof) and never auto-releases escrow. Physical fabric capture under real lighting remains `MANUAL_TEST_REQUIRED`.
