# WeaveID Backup & Disaster Recovery Guide

## 1. Files & Assets Included in a Full Safe Backup
Preserve and back up these directories/files regularly **while excluding plaintext credentials**:

| Component | Exact Workspace Path | Purpose |
| --- | --- | --- |
| **SQLite Database** | `backend/weaveid.db` | All users, products, orders, approvals, escrows & append-only ledger |
| **Catalogue Manifest & Images** | `assets/catalogue_manifest.csv`, `assets/clothing/` | 123 heritage textile `.webp` references |
| **Uploaded Product & Swatch Storage** | `backend/storage/product_images/`, `backend/storage/fingerprints/`, `backend/storage/verification_images/`, `backend/storage/escrow_evidence/`, `backend/storage/faiss_index/` | Persistent product photos, cloth swatches, visualizations & dispute files |
| **Datasets & Knowledge Bases** | `datasets/`, `knowledge_base/`, `metadata/` | 11,837 research images & KB files |
| **Source Code & Migrations** | `backend/`, `frontend/`, `docs/`, `reports/`, `*.bat`, `README.md` | Full application, Alembic versions & docs |
| **Sanitized Environment Template** | `.env.example` *(create clean copy without secret values!)* | Variable keys required on new machines |

> [!CAUTION]
> **NEVER include `.env` inside zip archives, USB handouts, Git commits, or public shares.** Store `LYZR_API_KEY` and `JWT_SECRET_KEY` separately in a secure password manager and populate `.env` locally only on the demonstration machine.

## 2. Safe PowerShell Backup Command (Secret-Free Archive)
First stop WeaveID cleanly so SQLite flushes cleanly, then archive everything **excluding** `.env`, `.venv`, `frontend/node_modules`, and `logs`:
```powershell
.\stop_weaveid.bat
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
New-Item -ItemType Directory -Force -Path backups | Out-Null
# Copy DB safely using SQLite hot-backup or stopped state
Compress-Archive -Path backend, frontend\src, frontend\public, frontend\tests, frontend\index.html, frontend\package.json, assets, knowledge_base, metadata, docs, reports, *.bat, README.md -DestinationPath "backups\weaveid_safe_backup_$ts.zip" -CompressionLevel Optimal
```
*(Exclude `.env` completely; re-create `.env` manually during restoration.)*

## 3. Restoration & Non-Destructive Startup Guarantee
1. Extract the safe backup archive into your target directory.
2. Create `.env` locally with `LYZR_API_KEY`, `LYZR_CORE_AGENT_ID`, `LYZR_VOICE_AGENT_ID`, `LYZR_CHAT_ENDPOINT`, and `JWT_SECRET_KEY`.
3. Recreate `.venv` (`pip install -r backend\requirements.txt`) and `npm --prefix frontend install`.
4. Run `setup_weaveid.bat` -> runs `alembic upgrade head` (preserves existing `weaveid.db` records cleanly without wiping data!) and rebuilds `frontend/dist`.
5. Run `check_weaveid.bat` then `start_weaveid.bat` to resume live service with all historical orders, swatches, and ledger hashes intact.
