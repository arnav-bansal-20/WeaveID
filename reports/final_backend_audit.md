# WeaveID — Final Backend Audit Report

## 1. Architecture & Endpoints
- **Framework:** FastAPI (`backend/app/main.py`) with `91` OpenAPI paths and `103` HTTP operations (`GET`, `POST`, `PATCH`, `DELETE`).
- **Database:** SQLite in WAL mode (`backend/weaveid.db`, `31` tables verified including `alembic_version`), managed via SQLAlchemy 2.0 + Alembic migrations (`alembic upgrade head` verified clean).
- **Backup Created Before Audit:** `backups/weaveid_backup_20261205_160911.db` (`823,296` bytes).

## 2. Core Engines Audited (`PASS`)
- **Auth (`routers/auth.py`):** Argon2id password hashes, HS256 JWT tokens, RBAC role guards, no self-elevation to `admin`.
- **Catalogue & Products (`routers/catalogue.py`, `routers/products.py`):** 123 reference items (`batch_01`–`batch_05`), `everyday` and `regional` collection aliases, multi-field search + sorting; draft products return `403` to buyers; buyer schemas strictly exclude `production_cost_paise`, `minimum_acceptable_price_paise`, `max_discount_pct`.
- **Matching & Negotiation (`matching_engine.py`, `routers/negotiations.py`):** 30 simulated B2B buyers imported; deterministic 100-point compatibility scoring; floor enforcement via `compute_minimum_permitted_price_paise`.
- **Approvals, Orders & Escrow (`approval_engine.py`, `order_engine.py`, `escrow_service.py`, `ledger_service.py`):** Explicit human approval required for listing publication, offers, order confirmation, milestone payout, delivery acceptance, and dispute resolution; atomic stock reservation; SHA-256 append-only ledger.
- **AI Context & Voice (`ai_context_service.py`, `routers/chat.py`, `routers/voice.py`):** Authorized context assembly, live tool execution (`/api/chat/tool-action`), Pillow photo inspection (`/api/chat/analyze-image`), redacted diagnostics (`/api/chat/diagnostics`), and LiveKit token gateway (`/api/voice/{start,end}`).

## 3. Automated Suite Status
- `.\.venv\Scripts\python.exe -m pytest backend\tests -q`: **38 passed**, `0` failed, `0` skipped (`59.59s`).
