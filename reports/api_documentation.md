# WeaveID Backend API Documentation

Base URL (local development): `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Fabric Fingerprint Demo: `http://127.0.0.1:8000/fingerprint-demo`
- Phase 4 Business Engine Demo: `http://127.0.0.1:8000/business-demo`
- Phase 5 Escrow & Ledger Demo: `http://127.0.0.1:8000/escrow-demo`

---

## Health & Static Assets
- `GET /health` — Database ping + seeded `catalogue_count` and `simulated_buyers_count`.
- `GET /assets/clothing/{path}` — Serves the 123 validated catalogue `.webp` files.
- `GET /storage/product_images/{path}` — Serves uploaded artisan product images.
- `GET /storage/verification_images/{path}` — Serves SIFT/RANSAC match visualizations.

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Registers `artisan` or `buyer` (blocks `admin` self-registration with `403`); returns JWT bearer token.
- `POST /api/auth/login` — Verifies Argon2 password hash; returns JWT bearer token.
- `GET /api/auth/me` — Returns authenticated user summary.

## Catalogue Reference (`/api/catalogue`)
- `GET /api/catalogue`, `GET /api/catalogue/regions`, `GET /api/catalogue/categories`, `GET /api/catalogue/collections`, `GET /api/catalogue/{catalogue_id}`

## Artisan & Buyer Management (`/api/artisans`, `/api/buyers`)
- `GET /api/artisans/me`, `PATCH /api/artisans/me`
- `GET /api/buyers/simulated` — 30 demonstration buyer profiles (`WB001`–`WB030`, `is_simulated=true`).
- `GET /api/buyers/me`, `PATCH /api/buyers/me` — Authenticated buyer profile.
- `POST /api/buyers/requirements`, `GET /api/buyers/requirements`, `PATCH /api/buyers/requirements/{req_id}`, `DELETE /api/buyers/requirements/{req_id}`

## Products & Inventory (`/api/products`)
- `POST /api/products`, `GET /api/products`, `GET /api/products/{product_id}`, `PATCH /api/products/{product_id}`, `DELETE /api/products/{product_id}`, `POST /api/products/{product_id}/images`

## Pricing & Matching (`/api/pricing`, `/api/products/{product_id}/matches`, `/api/matches`)
- `POST /api/pricing/calculate` — Computes gross sales, configurable commission (`5%` default), net receipt, cost, profit, and minimum permitted price (private fields omitted for buyers).
- `POST /api/pricing/validate-offer` — Checks offer against permitted minimum (private floor omitted for buyers).
- `POST /api/products/{product_id}/matches`, `GET /api/products/{product_id}/matches`, `GET /api/matches/{match_id}`

## Negotiations (`/api/negotiations`)
- `POST /api/negotiations`, `GET /api/negotiations`, `GET /api/negotiations/{id}`
- `POST /api/negotiations/{id}/offers`, `POST /api/negotiations/{id}/counteroffer`
- `POST /api/negotiations/{id}/request-acceptance`, `POST /api/negotiations/{id}/reject`, `GET /api/negotiations/{id}/history`

## Human-in-the-Loop Approvals (`/api/approvals`)
- `GET /api/approvals`, `GET /api/approvals/{approval_id}`
- `POST /api/approvals/{approval_id}/approve`, `POST /api/approvals/{approval_id}/reject`, `POST /api/approvals/{approval_id}/cancel`, `POST /api/approvals/{approval_id}/request-changes`

## Simulated Outreach (`/api/outreach`)
- `POST /api/outreach/drafts`, `GET /api/outreach`, `GET /api/outreach/{outreach_id}`

## Order Management (`/api/orders`)
- `POST /api/orders`, `GET /api/orders`, `GET /api/orders/{order_id}`
- `POST /api/orders/{order_id}/accept`, `POST /api/orders/{order_id}/accept-simulated`
- `POST /api/orders/{order_id}/request-confirmation`, `POST /api/orders/{order_id}/cancel`, `GET /api/orders/{order_id}/history`

## Fabric Fingerprinting (`/api/fingerprints`)
- `POST /api/fingerprints/register`, `GET /api/fingerprints`, `POST /api/fingerprints/search`, `GET /api/fingerprints/{fingerprint_id}`, `POST /api/fingerprints/{fingerprint_id}/verify`, `GET /api/fingerprints/{fingerprint_id}/history`

## Lyzr Core & Voice Agents (`/api/chat`, `/api/voice`)
- `POST /api/chat` (supports sanitized `product_id`/`negotiation_id`/`order_id`/`escrow_id` context), `POST /api/chat/voice-proposal`, `POST /api/chat/voice-financial-query` (queries real SQLite escrow balances/milestones for voice/text Q&A), `GET /api/chat/sessions`, `GET /api/chat/sessions/{session_id}/messages`
- `POST /api/voice/start`, `POST /api/voice/end`

## Simulated Milestone Escrow & Ledger (`/api/escrow`, `/api/orders/{order_id}/escrow`, `/api/artisans/me/earnings`, `/api/buyers/me/transactions`)
- `POST /api/orders/{order_id}/escrow`, `GET /api/orders/{order_id}/escrow`
- `POST /api/escrow/{escrow_id}/fund` (explicit buyer confirmation + exact total + idempotency key)
- `GET /api/escrow`, `GET /api/escrow/{escrow_id}`, `GET /api/escrow/{escrow_id}/milestones`, `GET /api/escrow/{escrow_id}/summary`
- `GET /api/escrow/{escrow_id}/ledger`, `GET /api/escrow/{escrow_id}/reconciliation`, `GET /api/escrow/{escrow_id}/integrity`
- `POST /api/escrow/{escrow_id}/milestones/{milestone_id}/evidence`, `GET /api/escrow/{escrow_id}/milestones/{milestone_id}/evidence`
- `POST /api/escrow/{escrow_id}/milestones/{milestone_id}/submit`, `POST /api/escrow/{escrow_id}/milestones/{milestone_id}/review`
- `POST /api/escrow/{escrow_id}/milestones/{milestone_id}/request-approval`, `POST /api/escrow/{escrow_id}/milestones/{milestone_id}/release`
- `POST /api/escrow/{escrow_id}/refund` (admin only), `GET /api/artisans/me/earnings`, `GET /api/buyers/me/transactions`

## Delivery & Fingerprint Gate (`/api/orders/{order_id}/dispatch`, `/api/orders/{order_id}/delivery`)
- `POST /api/orders/{order_id}/dispatch` (locks `registered_fingerprint_id`)
- `POST /api/orders/{order_id}/delivery/confirm-receipt`, `POST /api/orders/{order_id}/delivery/verify`, `POST /api/orders/{order_id}/delivery/accept`, `GET /api/orders/{order_id}/delivery`

## Disputes (`/api/orders/{order_id}/disputes`, `/api/disputes`)
- `POST /api/orders/{order_id}/disputes` (freezes unreleased milestones & notifies participants)
- `GET /api/disputes`, `GET /api/disputes/{dispute_id}`, `POST /api/disputes/{dispute_id}/evidence`, `POST /api/disputes/{dispute_id}/resolve` (`admin` only)
