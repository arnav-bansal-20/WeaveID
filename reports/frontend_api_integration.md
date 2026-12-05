# WeaveID Phase 6 — Frontend API Integration Report

## 1. OpenAPI & Backend Endpoint Coverage
- Verified live OpenAPI schema (`http://127.0.0.1:8000/openapi.json`): **89 API path entries** (86 from Phases 1–5.5 plus 3 Phase 6 endpoints documented below).
- All client calls route through [client.ts](file:///C:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/frontend/src/api/client.ts) using relative `/api/...` paths handled cleanly by the Vite proxy in development.

## 2. Phase 6 Backend Extensions Added for Clean Frontend Integration
1. `GET /api/products` (`backend/app/routers/products.py`): Added optional query filters `q`, `region`, `category`, `fabric`, `style`, and `max_price_paise` while preserving `list[...]` schema compatibility.
2. `GET /api/fingerprints/{fingerprint_id}/image` (`backend/app/routers/fingerprints.py`): Added JWT-authenticated image delivery gated by `_authorize_fingerprint_access(..., allow_order_buyer=True)` so authorized buyers/sellers can view the registered cloth swatch via `fetchAuthorizedBlobUrl` without opening `/storage/fingerprints` publicly.
3. `GET /api/escrow/{escrow_id}/milestones/{milestone_id}/evidence/{evidence_id}/file` (`backend/app/routers/escrow.py`): Added authorized milestone evidence preview/download for order participants.
4. `POST /api/chat/analyze-image` (`backend/app/routers/chat.py`): Added authenticated multipart endpoint accepting garment photos, extracting colour/brightness/resolution statistics via Pillow, finding candidate matches against `CatalogueItem`/`Product` metadata, and invoking Lyzr Core Agent (`6b10f5b24ff17e921e241164`) with explicit `vision_note` clarification that the LiveKit voice model did not inspect pixels.
5. Role-aware AI system guidance in `POST /api/chat` (`_build_sanitized_backend_context` in `backend/app/routers/chat.py`) and enriched summary fields on `OrderResponse` (`product_name`, `product_image_url`, `escrow_id`, `escrow_status`, `delivery_status`, `verification_status`, `registered_fingerprint_id` in `backend/app/schemas/business.py` and `backend/app/routers/orders.py`).

## 3. Domain-by-Domain Endpoint Mapping (`frontend/src/api/client.ts`)
| Frontend Namespace | Backend Endpoints Consumed | Purpose in UI |
| --- | --- | --- |
| `authApi` | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` | Buyer & Seller signup (`artisan` / `buyer`), JWT session bootstrap, role gating |
| `catalogueApi` | `GET /api/catalogue`, `GET /api/catalogue/regions`, `/categories`, `/collections`, static `/assets/catalogue/*` | Hero 2,000 ms slideshow, 123-item reference gallery showcase & filters |
| `productsApi` | `GET/POST /api/products`, `GET/PATCH /api/products/{id}`, `POST /api/products/{id}/images` | Buyer marketplace browsing, artisan 13-step voice/text draft creation & publish, photo uploads |
| `aiApi` | `POST /api/chat`, `POST /api/chat/analyze-image`, `POST /api/chat/voice-proposal`, `POST /api/chat/voice-financial-query`, `GET /api/chat/sessions`, `/sessions/{id}/messages` | Multilingual Core Agent conversations, garment photo Q&A, approval-card staging, live SQLite balance lookups |
| `voiceApi` | `POST /api/voice/start`, `POST /api/voice/end` | LiveKit WebRTC room orchestration & explicit room teardown |
| `fingerprintsApi` | `GET /api/fingerprints`, `/api/fingerprints/{id}`, `POST /api/fingerprints/register`, `POST /api/fingerprints/{id}/verify`, `GET /api/fingerprints/{id}/history`, `GET /api/fingerprints/{id}/image` | Swatch registration, delivery cloth verification (`MATCH`/`MISMATCH`/`UNCERTAIN`/`INSUFFICIENT_IMAGE_QUALITY`/`POSSIBLE_REUSED_IMAGE`), authorized reference blob preview |
| `buyersApi` & `artisansApi` | `GET /api/buyers/simulated`, `GET/PATCH /api/buyers/me`, `GET/POST/DELETE /api/buyers/requirements`, `GET /api/buyers/me/transactions`, `GET/PATCH /api/artisans/me`, `GET /api/artisans/me/earnings` | Profile editing, sourcing requirements, simulated buyer directory inspection (`WB001`–`WB030`), financial ledgers |
| `matchesApi` & `pricingApi` | `POST/GET /api/products/{id}/matches`, `POST /api/pricing/calculate` | Buyer compatibility scoring & deterministic commission/net payout previews |
| `negotiationsApi` & `approvalsApi` | `GET/POST /api/negotiations`, `/offers`, `/counteroffer`, `/request-acceptance`, `/reject`, `GET /api/approvals`, `/approve`, `/reject`, `/request-changes` | Floor-enforced offers & mandatory human-in-the-loop approval cards (`ApprovalRequest`) |
| `ordersApi` | `GET/POST /api/orders`, `GET /api/orders/{id}`, `/accept-simulated`, `/request-confirmation`, `/cancel`, `/dispatch`, `/delivery`, `/delivery/confirm-receipt`, `/delivery/verify`, `/delivery/accept` | End-to-end order lifecycle, simulated buyer confirmation, dispatch tracking, fingerprint delivery gate |
| `escrowApi` & `disputesApi` | `POST/GET /api/orders/{id}/escrow`, `GET /api/escrow`, `/api/escrow/{id}`, `/fund`, `/milestones/{m}/evidence`, `/submit`, `/review`, `/request-approval`, `/release`, `/ledger`, `/reconciliation`, `/integrity`, `GET /api/disputes`, `POST /api/orders/{id}/disputes`, `POST /api/disputes/{id}/evidence` | Simulated milestone escrow funding, evidence review, payout release, append-only ledger & disputes |
| `notificationsApi` | `GET /api/notifications`, `POST /api/notifications/{id}/read` | Unread alert counter & persistence across Seller/Buyer portals |

## 4. Verification Status
- All new Phase 6 backend additions verified via `.\.venv\Scripts\python.exe -m pytest backend\tests -v` (`31 passed in 35.99s`).
- Live proxy integration verified via `http://127.0.0.1:5173/api/catalogue?page=1&page_size=2` returning `total = 123`.
