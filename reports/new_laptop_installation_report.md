# WeaveID — Installation Report

**Date**: 2026-12-06  
**Final Verdict**: **INSTALLATION INCOMPLETE — BLOCKERS REMAIN**

---

## 1. Environment & Repository
- **Actual Project Directory**: `/Users/arnavbansal/Downloads/hack`
- **Host OS**: macOS (`Darwin ARNAVs-MacBook-Air.local 27.2.0 arm64`, 16 GB RAM, 276 GiB disk free) — *Note: this machine is macOS ARM64, not Windows, so `.bat` scripts cannot be executed natively here.*
- **Software Versions**: Python `3.14.7`, Node.js `v26.13.0`, npm `11.20.0`, Git `2.54.0`
- **GitHub Branch**: `weaveid-final-version` (`8e08f6b` — *Complete WeaveID final full-stack implementation*)

## 2. Extracted Private Assets
- **Source Archives / Folders**:
  - `WeaveID_Private_DB_and_Models.zip` (safely extracted via temp dir; 14 files):
    - `backend/weaveid.db` (741,376 bytes)
    - `backend/storage/` (9 files: FAISS index, vectors, index map, SIFT/ORB descriptors, DINOv2 embedding, sample product image, original & CLAHE swatch)
    - `models/dinov2-small/` (3 files: `config.json`, `model.safetensors`, `preprocessor_config.json`)
    - `EXTRACT_INSTRUCTIONS.txt`
  - `WeaveID_Private_Transfer/datasets/` (11,839 files copied/verified into `datasets/`)
- **Missing from GitHub Branch (`origin/weaveid-final-version`)**:
  - `backend/app/models/ai_approval.py`
  - `backend/app/models/authentication.py`
  - `backend/app/models/escrow.py`
  - `backend/app/models/marketplace.py`
  *(Referenced by `backend/app/models/__init__.py`, but absent from commit `8e08f6b` and not included in the private transfer ZIPs.)*

## 3. Environment Configuration (`.env`)
- `.env` is present in project root and gitignored.
- Verified required keys present without exposing values: `LYZR_API_KEY` (len=47), `LYZR_CORE_AGENT_ID` (len=24), `LYZR_CHAT_ENDPOINT`, `LYZR_VOICE_AGENT_ID` (len=24), `LYZR_VOICE_START_ENDPOINT`, `LYZR_VOICE_END_ENDPOINT`, `JWT_SECRET_KEY` (len=44). No machine-specific absolute paths detected.

## 4. Database & Catalogue Verification
- **Actual Database Path**: `backend/weaveid.db` (backed up to `backups/weaveid_backup_initial.db`)
- **Integrity**: `PRAGMA integrity_check` = `ok`; `PRAGMA foreign_key_check` = `0 violations`
- **Key Row Counts**: `catalogue_items`: 123, `buyer_profiles`: 31, `buyer_requirements`: 30, `users`: 3, `artisan_profiles`: 1, `products`: 1, `product_images`: 1, `fabric_fingerprints`: 1, `roles`: 3
- **Catalogue Collections (123 total)**:
  - `regional_state`: 56
  - `regional_union_territory`: 16
  - `signature_sarees`: 9
  - `signature_kurtas`: 9
  - `everyday_sarees`: 9 (W091–W099 verified)
  - `everyday_womenswear`: 9
  - `everyday_menswear`: 9
  - `festive`: 6
- **Catalogue Images**: 123/123 present, 0 missing, 0 decode errors.

## 5. Datasets & Model Verification
- **Datasets (`datasets/`, 11,839 files total)**:
  - `TextileClass-7`: 6,286 files
  - `HandloomGCN`: 3,200 files
  - `Fabric-WeaveNet`: 2,000 files
  - `Neural-Loom`: 353 files
- **Local DINOv2 (`models/dinov2-small`)**: Loaded locally (`local_files_only=True`) in 0.08s; inference returned `torch.Size([1, 384])`.
- **FAISS (`backend/storage/faiss_index/fabric_dinov2.faiss`)**: Loaded cleanly (`ntotal=1, d=384`).
- **OpenCV SIFT / ORB**: Extracted 2,142 SIFT keypoints and 500 ORB keypoints on `fp_1_0d1f30993364.jpg`.
- **Platform Note**: Importing `torch` and `faiss` together in one Python process on macOS ARM64 caused SIGSEGV (exit 139) due to OpenMP library conflict, while each works independently.

## 6. Dependencies & Frontend Build
- **Backend (`.venv`)**: Installed all dependencies from `backend/requirements.txt` (`fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `torch`, `transformers`, `faiss-cpu`, `opencv-contrib-python-headless`, `pytest`, etc.).
- **Frontend (`frontend/`)**: `npm ci` and `npm run build` (`tsc -b && vite build`) succeeded in 223ms; `frontend/dist/index.html` and assets generated.

## 7. Automated & Live API Tests
- **Lyzr Core Agent (`test_lyzr_api.py`)**: **5/5 PASSED** (live HTTP 200 against `6b10f5b24ff17e921e241164`: connectivity, textile knowledge, market prices, simulated buyer matching, Hindi response).
- **Lyzr Voice Agent (`test_voice_agent.py --test-api`)**: **PASSED** (`POST /v1/sessions/start` → HTTP 200, `agentDispatched: true`, `wss://lyzr-4tysgnt4.livekit.cloud`; `POST /v1/sessions/end` → HTTP 204).
- **Backend `pytest` & FastAPI Server (`http://127.0.0.1:8000/`)**: **BLOCKED** — `ModuleNotFoundError: No module named 'app.models.ai_approval'` when importing `app.main` or `tests/conftest.py`.
- **Browser / Buyer & Seller Portal / Microphone / Physical Cloth Verification**: **NOT RUN / REMAINING MANUAL** (blocked on backend startup for portal E2E; microphone/speaker and physical cloth capture require manual hardware testing).

## 8. Startup & Shutdown Commands
- **Windows First-Time Setup**: `install_and_run_weaveid.bat` (created)
- **Windows Daily Start / Stop**: `start_weaveid.bat` / `stop_weaveid.bat`
- **Expected URL (once missing models are restored)**: `http://127.0.0.1:8000/` (`/health`, `/docs`)

## 9. Remaining Blocker to Resolve
Ask your teammate to push the 4 missing ORM model files from their laptop to `weaveid-final-version` (or share them privately):
- `backend/app/models/ai_approval.py`
- `backend/app/models/authentication.py`
- `backend/app/models/escrow.py`
- `backend/app/models/marketplace.py`

Once those 4 files are in `backend/app/models/`, run `pytest` and start the server with `.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`.
