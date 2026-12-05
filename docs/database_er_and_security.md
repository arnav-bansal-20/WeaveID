# Database ER Diagram, API Architecture & Verification Results

## 1. Database Entity-Relationship Diagram (SQLite — 29 Application Tables)

```mermaid
erDiagram
  ROLES ||--o{ USERS : assigns
  USERS ||--o| ARTISAN_PROFILES : owns
  USERS ||--o| BUYER_PROFILES : owns
  ARTISAN_PROFILES ||--o{ PRODUCTS : lists
  PRODUCTS ||--o{ PRODUCT_IMAGES : has
  PRODUCTS ||--|| PRODUCT_INVENTORIES : tracks
  PRODUCTS ||--o{ FABRIC_FINGERPRINTS : registers
  FABRIC_FINGERPRINTS ||--o{ VERIFICATION_RECORDS : logs
  BUYER_PROFILES ||--o{ BUYER_REQUIREMENTS : posts
  PRODUCTS ||--o{ BUYER_MATCHES : scores
  PRODUCTS ||--o{ NEGOTIATIONS : opens
  NEGOTIATIONS ||--o{ NEGOTIATION_OFFERS : records
  ARTISAN_PROFILES ||--o{ ORDERS : fulfills
  BUYER_PROFILES ||--o{ ORDERS : places
  ORDERS ||--|{ ORDER_ITEMS : contains
  ORDERS ||--o| ORDER_DELIVERIES : tracks
  ORDERS ||--o| ESCROW_ACCOUNTS : locks
  ESCROW_ACCOUNTS ||--|{ ESCROW_MILESTONES : splits
  ESCROW_MILESTONES ||--o{ MILESTONE_EVIDENCES : attaches
  ESCROW_ACCOUNTS ||--o{ TRANSACTION_EVENTS : appends
  ORDERS ||--o{ DISPUTES : raises
  DISPUTES ||--o{ DISPUTE_EVIDENCES : collects
  USERS ||--o{ CONVERSATION_SESSIONS : starts
  CONVERSATION_SESSIONS ||--o{ CONVERSATION_MESSAGES : stores
  USERS ||--o{ APPROVAL_REQUESTS : approves
```

## 2. API Architecture (`89` FastAPI OpenAPI Paths)
- **Authentication & Profiles:** `/api/auth/*`, `/api/artisans/*`, `/api/buyers/*`, `/api/notifications/*`
- **Catalogue & Marketplace:** `/api/catalogue/*`, `/api/products/*`, `/api/pricing/calculate`, `/api/products/{id}/matches`, `/api/negotiations/*`, `/api/approvals/*`, `/api/orders/*`
- **Fabric Verification:** `/api/fingerprints/register`, `/verify`, `/history`, `/search`, `/api/fingerprints/{id}/image`, `/api/orders/{id}/delivery/*`
- **Simulated Escrow & Disputes:** `/api/orders/{id}/escrow`, `/api/escrow/{id}/fund`, `/milestones/{m}/evidence`, `/review`, `/request-approval`, `/release`, `/ledger`, `/reconciliation`, `/integrity`, `/api/disputes/*`
- **Lyzr AI & Voice:** `/api/chat`, `/api/chat/analyze-image`, `/api/chat/voice-proposal`, `/api/chat/voice-financial-query`, `/api/voice/start`, `/api/voice/end`
- **Unified Production Frontend Catch-All:** `backend/app/main.py` serves `frontend/dist/` assets and SPA index fallback safely (`404` JSON preserved for `/api/*` and `/storage/*`).

## 3. Security Architecture Highlights
- Password hashing (`pbkdf2_sha256` / Passlib), HS256 JWT (`JWT_SECRET_KEY`), strict role gates (`buyer`, `artisan`, `admin`), IDOR ownership checks on all tenant entities, unmounted private storage directories (`/storage/fingerprints`, `/storage/escrow_evidence`) served only via participant-authorized routes, integer-paise math, append-only SQLite triggers on `transaction_events` (`BEFORE UPDATE` / `BEFORE DELETE`), and `.env` isolation keeping `LYZR_API_KEY` invisible to clients.

## 4. Testing Methodology & Actual Experimental Results
- **Backend Suite:** `.\.venv\Scripts\python.exe -m pytest backend\tests -v` -> **32 passed, 0 failed, 0 warnings (`35.66s`)**.
- **Playwright Chromium Suite (Desktop & Mobile Pixel 5):** `4 passed, 0 failed, 0 skipped (`44.6s`)`, `0` console errors, `0` horizontal scroll overflow across `360px`–`1920px`.
- **CV Benchmark (`reports/fabric_verification_evaluation.md`, 120 pairs):** `Hybrid_Engine` Precision `1.0000`, Recall `1.0000`, `FAR = 0.0000` across synthetic positives & cross-garment/same-pattern negatives (`5` `UNCERTAIN`, `7` quality rejections, `157.53 ms` avg).
- **Main Financial Scenario Verified (`seed_demo.py` & `test_phase7_fullstack_verification.py`):** `10` sarees × `₹3,500` (`₹35,000` gross, min floor `₹3,000`, 10% max discount -> `₹3,150` min permitted price, `5%` commission = `₹1,750`, artisan entitlement = `₹33,250`, estimated profit = `₹11,250`).

## 5. Limitations & Future Scope
- **Current Limitations:** Simulated escrow ledger (`is_simulated=true`), artisan-defaulted LiveKit Voice Agent audio prompt (`6b10fdf36793953bba764c57`) requiring buyer disclaimerbanner, visual CV similarity != physical handloom authentication, manual browser verification needed for physical mic/camera.
- **Future Scope:** Razorpay Route / UPI escrow webhook adapter, second dedicated Buyer Lyzr Voice Agent ID, PostgreSQL production deployment, physical macro-lens capture benchmark dataset, and offline-queued PWA service worker.
