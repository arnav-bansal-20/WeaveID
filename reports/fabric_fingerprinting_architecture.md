# WeaveID Hybrid Fabric Fingerprinting Architecture

## 1. Purpose & Scientific Boundaries
WeaveID's fabric fingerprinting engine determines whether a later verification photograph is visually and geometrically consistent with a previously registered photograph of a physical textile piece.

**Important limitations:** Visual matching does **not** independently certify handloom vs. powerloom manufacturing, pure silk or fibre composition, geographic origin, GI status, artisan ownership, or physical delivery. Borderline or low-evidence cases return `UNCERTAIN`. Escrow payments must never be released automatically based solely on image similarity.

---

## 2. Pipeline Stages

1. **Image Preprocessing (`backend/app/services/fingerprinting/preprocessing.py`)**
   - Decodes image via Pillow (`verify()` + `load()`), applies EXIF orientation correction, and computes original SHA-256.
   - Preserves the raw original file under `backend/storage/fingerprints/originals/` (or `verification_images/originals/`).
   - Evaluates quality gates before CLAHE: minimum dimensions (`256x256`), sharpness (`Laplacian variance >= 45.0`), and mean grayscale brightness (`30.0 <= mean <= 235.0`).
   - Preserves aspect ratio up to `1024px`, converts to grayscale, and applies CLAHE (`clipLimit=2.0`, `tileGridSize=(8,8)`), saving processed images separately.

2. **Classical Computer Vision (`backend/app/services/fingerprinting/classical_cv.py`)**
   - **SIFT** (`cv2.SIFT_create`, `NORM_L2`, float32 descriptors, saved in `.npz`).
   - **ORB** (`cv2.ORB_create`, `NORM_HAMMING`, uint8 binary descriptors, saved in `.npz`).
   - KNN matching (`k=2`) with Lowe's ratio test (`0.75` for SIFT, `0.78` for ORB).
   - **RANSAC Geometric Verification** (`cv2.findHomography` with `cv2.RANSAC`, threshold `5.0px`): computes inlier count, inlier ratio, spatial coverage of inliers, and homography matrix validity (determinant `0.1 < det < 10.0`, singular-value ratio `<= 5.0`, corner area bounds) to reject degenerate or repeated-pattern false matches.
   - Generates a side-by-side visualization showing rejected candidate matches and green RANSAC inliers.

3. **Deep Visual Embeddings & Vector Search (`dinov2_embedder.py`, `vector_index.py`)**
   - **DINOv2 (`facebook/dinov2-small`)** executed on CPU (cached locally via Hugging Face `transformers`, 384-dim L2-normalized `[CLS]` embedding, persisted as `.npy`).
   - **FAISS (`faiss-cpu` `IndexFlatIP`)** persisted in `backend/storage/faiss_index/` with `index_map.json` mapping vector rows to database `fingerprint_id`, `piece_code`, `product_id`, and `artisan_id` (with NumPy cosine fallback if FAISS is unavailable).

4. **Hybrid Decision Engine (`hybrid_engine.py`)**
   - Combines quality gate, SHA-256 exact duplicate detection (`POSSIBLE_REUSED_IMAGE`), SIFT+RANSAC geometry, complementary ORB, and DINOv2 cosine similarity.
   - Outputs `MATCH`, `MISMATCH`, `UNCERTAIN`, `INSUFFICIENT_IMAGE_QUALITY`, or `POSSIBLE_REUSED_IMAGE`.
   - High DINOv2 cosine similarity alone (`>= 0.78`) without consistent local RANSAC geometry routes to `UNCERTAIN` rather than `MATCH`.

---

## 3. Provisional Prototype Thresholds

| Parameter | Default | Role |
|---|---:|---|
| `min_width` / `min_height` | `256` px | Minimum crop/photo resolution |
| `blur_laplacian_var_min` | `45.0` | Reject blurry photos |
| `brightness_min` / `brightness_max` | `30.0` / `235.0` | Reject dark/overexposed photos |
| `sift_lowe_ratio` / `orb_lowe_ratio` | `0.75` / `0.78` | KNN ratio filtering |
| `match_min_inliers` | `15` | Minimum RANSAC inliers for `MATCH` |
| `match_min_inlier_ratio` | `0.25` | Minimum inlier fraction |
| `match_min_spatial_coverage` | `0.08` | Minimum spatial spread across swatch |
| `match_min_dinov2_similarity` | `0.72` | Minimum DINOv2 cosine when available |

*Note: All thresholds are provisional prototype defaults until calibrated on paired physical textile photographs.*

---

## 4. Database & API Integration
- **Migration:** `0da88afc3a87_phase3_fabric_fingerprinting.py` extends `fabric_fingerprints` and `verification_records` without modifying or resetting existing records.
- **Endpoints:**
  - `POST /api/fingerprints/register` (artisan owner / admin)
  - `GET /api/fingerprints` (role & ownership scoped)
  - `GET /api/fingerprints/{fingerprint_id}`
  - `POST /api/fingerprints/{fingerprint_id}/verify` (artisan owner, order-linked buyer, or admin)
  - `GET /api/fingerprints/{fingerprint_id}/history`
  - `POST /api/fingerprints/search` (artisan / admin, scoped to authorized records)
  - `GET /fingerprint-demo` (isolated technical demo UI)

---

## 5. Windows Setup & Execution Commands

```powershell
# Install dependencies (from WeaveID/)
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Apply migrations
Push-Location backend ; ..\.venv\Scripts\python.exe -m alembic upgrade head ; Pop-Location

# Run dataset evaluation benchmark
.\.venv\Scripts\python.exe backend\scripts\evaluate_fingerprinting.py

# Run full pytest suite
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Start FastAPI server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```
