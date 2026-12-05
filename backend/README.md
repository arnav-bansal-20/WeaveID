# WeaveID Backend API

Modular FastAPI + SQLAlchemy + Alembic backend foundation for WeaveID (SQLite for local development, PostgreSQL-compatible schema).

---

## Architecture

- `app/config.py`: Loads configuration from root `WeaveID/.env`.
- `app/database.py`: SQLAlchemy engine with `PRAGMA foreign_keys=ON` enforcement for SQLite.
- `app/models/`: Normalized relational models (`user.py`, `marketplace.py`, `ai_approval.py`, `authentication.py`, `escrow.py`).
- `app/security/`: Argon2 password hashing (`argon2-cffi`), JWT access tokens (`PyJWT`), role-based dependencies (`artisan`, `buyer`, `admin`).
- `app/services/`:
  - `business_rules.py`: Integer paise floor price calculation `max(floor, ceil(asking * (1 - max_discount/100)))`, inventory checks, approval enforcement.
  - `lyzr_client.py`: Async HTTPX client for Lyzr Core Agent and LiveKit Voice Agent (`x-api-key` kept strictly server-side).
  - `image_storage.py`: Pillow-verified safe uploads with UUID filenames and path-traversal guards.
  - `catalogue_importer.py` & `buyer_importer.py`: Idempotent data seeders.
  - `escrow_service.py`, `ledger_service.py`, `delivery_service.py`, `dispute_service.py`: Phase 5 simulated milestone escrow, SHA-256 hash-chained append-only ledger, fingerprint-gated delivery verification, and dispute resolution.
  - `fingerprint_service.py`: Phase 3 hybrid SIFT/ORB/RANSAC/DINOv2/FAISS fabric verification engine.
- `app/routers/`: `health`, `auth`, `catalogue`, `artisans`, `products`, `chat`, `voice`, `buyers`, `fingerprints`, `pricing`, `matches`, `negotiations`, `approvals`, `outreach`, `orders`, `escrow`, `delivery`, `disputes`.

---

## Windows PowerShell Setup & Commands

Run from the root `WeaveID` folder using the shared virtual environment `.venv`:

```powershell
# 1. Install backend dependencies
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 2. Run Alembic database migrations
Push-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
Pop-Location

# 3. Seed roles, 123 catalogue items, and 30 simulated buyers
.\.venv\Scripts\python.exe backend\scripts\seed_initial_data.py

# 4. Run automated pytest suite (uses isolated temporary SQLite DB)
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# 5. Start the FastAPI server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

- **Swagger UI:** http://127.0.0.1:8000/docs
- **Escrow Demo UI:** http://127.0.0.1:8000/escrow-demo
- **Health Endpoint:** http://127.0.0.1:8000/health

---

## Environment Variables (`WeaveID/.env`)

See [backend/.env.example](.env.example). Required keys in root `.env`:
- `LYZR_API_KEY`
- `LYZR_CORE_AGENT_ID` (`6b10f5b24ff17e921e241164`)
- `LYZR_CHAT_ENDPOINT` (`https://agent-prod.studio.lyzr.ai/v3/inference/chat/`)
- `LYZR_VOICE_AGENT_ID` (`6b10fdf36793953bba764c57`)
- `LYZR_VOICE_START_ENDPOINT` (`https://voice-livekit.studio.lyzr.ai/v1/sessions/start`)
- `LYZR_VOICE_END_ENDPOINT` (`https://voice-livekit.studio.lyzr.ai/v1/sessions/end`)
- `JWT_SECRET_KEY`

---

## Known Limitations

- All escrow funding, milestone releases, commissions, and refunds are strictly **simulated** (`is_simulated=true`); no real bank, UPI, or card gateway is connected.
- The Lyzr LiveKit Voice Agent uses its configured knowledge base and does not directly query SQLite; voice financial Q&A relies on `POST /api/chat/voice-financial-query` fetching verified DB numbers first.
- In-memory rate limiting (`SlidingWindowRateLimiter`) resets on process restart and is single-process only.
- All 123 catalogue entries are AI-generated illustrative references (`generated_illustration_unverified`), not real artisan inventory.
- All 30 imported buyer profiles (`WB001`–`WB030`) are fictional simulation records (`is_simulated=true`).
