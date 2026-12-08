# WeaveID — Voice-First Multilingual Agentic AI Marketplace & Fabric Verification System

**WeaveID** connects Indian rural handloom artisans directly with buyers through multilingual voice/text AI (Lyzr + LiveKit), deterministic buyer matching, strict human-in-the-loop approvals, simulated 30–30–40 milestone escrow with a hash-chained transaction ledger, and hybrid computer-vision fabric verification (`SHA-256` + `SIFT` + `ORB` + `RANSAC` + `DINOv2` + `FAISS`).

---

## Quick Start (Windows)

```bat
:: 1. First-time setup (creates .venv if missing, installs backend & frontend deps, migrates SQLite, builds UI)
copy .env.example .env
:: Edit .env and add your LYZR_API_KEY and a strong JWT_SECRET_KEY
setup_weaveid.bat

:: 2. Verify environment, database, catalogue (123 items), datasets & batch folders
check_weaveid.bat

:: 3. Launch unified production app (FastAPI + built React UI on port 8000)
start_weaveid.bat
```

- **Application URL:** http://127.0.0.1:8000/
- **API Health:** http://127.0.0.1:8000/health
- **Swagger API Docs:** http://127.0.0.1:8000/docs
- **Demo Seller:** `demo.seller@weaveid.in` / `DemoSeller!2026`
- **Demo Buyer:** `demo.buyer@weaveid.in` / `DemoBuyer!2026`
- **Safe Shutdown:** End any active browser voice sessions, then run `stop_weaveid.bat`

### Manual Developer Mode (Two Terminals)
```bat
:: Terminal 1 — FastAPI Backend
.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

:: Terminal 2 — Vite React Dev Server
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

---

## Architecture Highlights
- **Separate Portals:** Rural-friendly Voice/Photo **Seller Portal** (`/seller`) and maroon-and-ivory **Buyer Marketplace** (`/buyer`) backed by one SQLite database (`backend/weaveid.db`, 31 tables) with automatic 4-second live synchronization.
- **Restored 123-Item Catalogue across 8 Collections:** Regional States (`56`), Union Territories (`16`), Signature Sarees (`9`), Signature Kurtas (`9`), Everyday Sarees (`9`: `W091`–`W099`), Everyday Women's (`9`), Everyday Men's (`9`), and Festive (`6`) from preserved `batch01`–`batch5` archives.
- **Context-Aware Lyzr AI:** Passes authorized SQLite snapshots (`catalogue_id`, `product_id`, `order_id`, `escrow_id`, `fingerprint_id`, `current_page`) to Lyzr Core (`6b10f5b24ff17e921e241164`) and syncs live room context to Voice (`6b10fdf36793953bba764c57`) with instant session reset across product switches.
- **Hybrid Fabric Verification (`/verify`):** Combines image quality gating, SHA-256 duplicate checks, OpenCV SIFT/ORB + RANSAC homography, and local `facebook/dinov2-small` embeddings with `faiss-cpu`.
- **Simulated Mode Disclosures:** Directory buyers (`WB001`–`WB030`) and milestone escrow balances (`is_simulated=true`) operate strictly inside WeaveID's simulated ledger without real bank transfers.

---

## Documentation
- Complete Technical & Viva Guide: [WeaveID_Complete_Project_Guide.docx](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/WeaveID_Complete_Project_Guide.docx)
- Quick-Start Guide: [WeaveID_Quick_Start.docx](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/WeaveID_Quick_Start.docx)
- Audit & Test Reports: `reports/final_*.md` and `reports/final_feature_status.csv`
