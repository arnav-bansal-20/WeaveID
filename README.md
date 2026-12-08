# WeaveID

**Voice-First Multilingual Agentic AI Marketplace & Hybrid Fabric Verification Platform**

WeaveID connects rural Indian handloom artisans directly with buyers through multilingual voice and text AI (Lyzr + LiveKit), deterministic buyer matching, human-in-the-loop approval gates, simulated 30–30–40 milestone escrow with a hash-chained ledger, and hybrid computer-vision fabric fingerprinting (`SHA-256` + `SIFT` + `ORB` + `RANSAC` + `DINOv2` + `FAISS`).

---

## Architecture Overview

| Layer | Stack & Responsibilities |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, LiveKit Client (`frontend/`) |
| **Backend API** | FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, Argon2id + JWT Auth (`backend/`) |
| **Database** | SQLite (`backend/weaveid.db`, 31 tables) — unified store with live buyer/seller sync |
| **Fabric Verification** | Image quality checks, `SHA-256` dedup, OpenCV `SIFT`/`ORB` + `RANSAC`, local `facebook/dinov2-small` + `faiss-cpu` |
| **AI & Voice Agents** | Lyzr Core Agent (contextual snapshots per product/order) & Lyzr LiveKit Voice Agent (multilingual WebRTC) |
| **Escrow & Ledger** | Simulated 30–30–40 milestone state machine, approval-gated releases, append-only hash-chained transaction log |

### Key Portals & Catalogue
- **Seller Workspace (`/seller`)**: Voice/photo product onboarding, pricing floor & discount guardrails, buyer matching, approval queue, and earnings/escrow tracking.
- **Buyer Marketplace (`/buyer`)**: 123-item illustrative textile catalogue across 8 collections (`regional_state`: 56, `regional_union_territory`: 16, `signature_sarees`: 9, `signature_kurtas`: 9, `everyday_sarees`: 9 `W091`–`W099`, `everyday_womenswear`: 9, `everyday_menswear`: 9, `festive`: 6), live artisan listings, negotiations, and order tracking.
- **Verification Centre (`/verify`)**: Reference fabric registration and authenticity matching.

---

## Repository Structure

```text
.
├── backend/                  # FastAPI app, Alembic migrations, CV engine, tests
│   ├── app/                  # Routers, models, schemas, services, security
│   ├── migrations/           # Alembic migration environment & revisions
│   ├── scripts/              # Cross-platform server & seed utilities
│   └── tests/                # Pytest integration & security suite
├── frontend/                 # React + Vite + TypeScript SPA
├── assets/                   # Catalogue manifest & curated imagery
├── batch01/ .. batch5/       # Preserved catalogue image batches
├── knowledge_base/           # Textile, pricing, escrow, and buyer reference docs
├── docs/                     # Project guides, pitch deck, setup documentation
├── reports/                  # Audit, test, and installation reports
├── setup_weaveid.{sh,bat}    # First-time setup (venv, deps, DB migrations, UI build)
├── check_weaveid.{sh,bat}    # Environment, DB, dataset, and build readiness check
├── start_weaveid.{sh,bat}    # Launch unified FastAPI + built React server (:8000)
├── stop_weaveid.{sh,bat}     # Graceful shutdown for ports 8000 / 5173
├── test_lyzr_api.py          # Live Lyzr Core Agent connectivity & retrieval suite
└── test_voice_agent.py       # Live Lyzr Voice + LiveKit session pre-flight check
```

> **Local-only / gitignored assets** (transferred privately, never committed): `.env`, `backend/weaveid.db`, `backend/storage/`, `models/dinov2-small/`, `datasets/`, `_source_archives/`.

---

## Prerequisites

- **Python** `3.11+`
- **Node.js** `20+` and **npm**
- **Git**

---

## Configuration

Copy `.env.example` to `.env` in the repository root and configure your credentials:

```bash
cp .env.example .env
```

Required variables:
- `LYZR_API_KEY` — Lyzr Studio API key
- `LYZR_CORE_AGENT_ID` — Core intelligence agent ID
- `LYZR_VOICE_AGENT_ID` — Multilingual LiveKit voice agent ID
- `LYZR_CHAT_ENDPOINT`, `LYZR_VOICE_START_ENDPOINT`, `LYZR_VOICE_END_ENDPOINT`
- `JWT_SECRET_KEY` — Strong random secret (`openssl rand -hex 32`)

Never commit `.env` or expose API credentials.

---

## Quick Start

### macOS / Linux

```bash
# 1. First-time setup (creates .venv, installs Python & npm deps, runs migrations, builds UI)
./setup_weaveid.sh

# 2. Verify environment, SQLite DB, 123 catalogue items, datasets & frontend build
./check_weaveid.sh

# 3. Start unified production server (FastAPI + React SPA on port 8000)
./start_weaveid.sh

# 4. Stop server
./stop_weaveid.sh
```

### Windows

```bat
setup_weaveid.bat
check_weaveid.bat
start_weaveid.bat
stop_weaveid.bat
```

### Developer Mode (Hot Reload)

Run backend and frontend separately for active development:

```bash
# Terminal 1 — FastAPI backend (:8000)
.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Vite dev server (:5173)
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

---

## Endpoints & Demo Accounts

| Resource | URL |
| --- | --- |
| **Application** | http://127.0.0.1:8000/ |
| **Health Check** | http://127.0.0.1:8000/health |
| **API Docs (Swagger)** | http://127.0.0.1:8000/docs |

| Role | Email | Password |
| --- | --- | --- |
| **Demo Seller** | `demo.seller@weaveid.in` | `DemoSeller!2026` |
| **Demo Buyer** | `demo.buyer@weaveid.in` | `DemoBuyer!2026` |

---

## Testing

```bash
# Backend automated test suite
cd backend && ../.venv/bin/pytest -v

# Frontend TypeScript check & production build
cd frontend && npm run build

# Live Lyzr Core & Voice API pre-flight checks (uses .env credentials)
.venv/bin/python test_lyzr_api.py
.venv/bin/python test_voice_agent.py --test-api
```

---

## Simulated Mode Disclosure

- Directory buyers (`WB001`–`WB030`) and milestone escrow balances (`is_simulated=true`) operate strictly within WeaveID's internal simulated ledger. No real financial transactions or bank transfers are executed.

---

## Documentation

- [Complete Project Guide](docs/WeaveID_Complete_Project_Guide.docx)
- [Quick-Start Guide](docs/WeaveID_Quick_Start.docx)
- [Teammate Setup Guide](docs/WeaveID_Teammate_Setup_Guide.docx)
- [Project Summary](docs/WeaveID_Project_Summary.md)
- [Pitch Deck](docs/WeaveID%20Pitch%20Deck.pdf)
- Audit & installation reports in `reports/`
