# Workflows & Core Engines

## 1. Seller Workflow (`/seller/*`)
1. Register/Login (`role="artisan"`) -> auto-redirects to `/seller`.
2. Switch language across 12 supported Indian scripts and talk/type with `AiAssistantWidget`.
3. Open **Sell a Product** (`/seller/products/new`): walk 13 guided voice/text slots, attach garment photos (`ImageUploadControl`), compute fair margins (`POST /api/pricing/calculate`), save draft (`POST /api/products`), and click **Explicit Artisan Approval: Publish Now**.
4. Open **Find Buyers** (`/seller/buyers`): score compatibility against 30 simulated + real registered buyers (`POST /api/products/{id}/matches`).
5. Review negotiations (`/seller/negotiations`), issue floor-protected counteroffers, and approve cards in **Approvals** (`/seller/approvals`).
6. Register cloth border/pallu swatch on `/verify` -> upload milestone yarn/weaving evidence on `/seller/escrow/:id` -> attach fingerprint on `/seller/orders` & dispatch parcel.

## 2. Buyer Workflow (`/buyer/*`)
1. Register/Login (`role="buyer"`) -> auto-redirects to `/buyer`.
2. View `2,000 ms` auto-advancing showcase (`HeroSlideshow.tsx`), search/filter 123 Reference Catalogue images vs Published Artisan Listings (`/buyer/catalogue`), or inspect garments with photo/text AI (`/buyer/assistant`).
3. Add items to Cart (`/buyer/cart`) or submit price offers (`/buyer/products/:id`), track negotiations (`/buyer/negotiations`), initiate orders (`/buyer/orders/:id`), create & fund simulated escrow (`Simulate Fund`).
4. Review seller milestone evidence (**Accept Evidence** / **Reject Evidence**) and approve milestone releases (`Approve & Release`).
5. Click **Confirm Receipt of Cloth**, open **Verify Received Cloth** (`/verify?orderId=...`), upload a verification photo, inspect AI plain-language result, then **Accept Delivery** or **Raise Dispute & Freeze Escrow** (`/buyer/disputes`).

## 3. Hybrid Fabric Fingerprinting Pipeline

```mermaid
flowchart LR
  Upload["Raw Cloth Photo (No Client Recompression)"] --> SHA["SHA-256 Exact Hash Check"]
  SHA -->|"Same Hash as Registered Swatch"| Reused["POSSIBLE_REUSED_IMAGE"]
  SHA -->|"New File Hash"| Prep["OpenCV Quality Gate (Resolution, Blur, Brightness)"]
  Prep -->|"Failed Gate"| QualFail["INSUFFICIENT_IMAGE_QUALITY"]
  Prep -->|"Passed Gate"| Match["SIFT + ORB Keypoints + RANSAC Homography + DINOv2 Cosine"]
  Match -->|"Valid Geometry & High Inliers"| Pass["MATCH (Does NOT Auto-Release Escrow)"]
  Match -->|"Borderline Similarity Only"| Unc["UNCERTAIN (Prompt Better Daylight Photo)"]
  Match -->|"Low Features & Low Geometry"| Diff["MISMATCH (Allow Retake, Manual Review, or Dispute)"]
```

## 4. Buyer Matching, Negotiation & Human Approval Engines
- **Buyer Matching (`backend/app/services/matching.py`):** Evaluates category/style overlap, fabric fit, quantity overlap, price compatibility within artisan's permitted range, and staleness (`product_snapshot_updated_at`) across real and simulated buyers (`WB001`–`WB030`).
- **Negotiation Engine (`backend/app/routers/negotiations.py`):** Computes `min_permitted = max(minimum_acceptable_price_paise, round(asking_price_paise * (1 - max_discount_pct / 100)))`. Offers below floor are automatically recorded as `REJECTED_OUT_OF_BOUNDS` in immutable `negotiation_offers`.
- **Human-in-the-Loop Approvals (`backend/app/services/approval_engine.py`):** Stages `ApprovalRequest` cards with SHA-256 `record_version_hash`, `expires_at`, and unique execution `idempotency_key`. Replay or tampering fails cleanly (`409`/`410`).

## 5. Simulated Escrow State Machine (`backend/app/services/escrow_service.py`)

```mermaid
stateDiagram-v2
  [*] --> AWAITING_FUNDING: Order Confirmed & Escrow Created
  AWAITING_FUNDING --> FUNDED: Buyer Simulated Fund (100% Locked)
  AWAITING_FUNDING --> CANCELLED: Order Cancelled Unfunded
  FUNDED --> IN_PROGRESS: Milestone 1 Evidence Submitted
  IN_PROGRESS --> AWAITING_DELIVERY_VERIFICATION: Parcel Dispatched with Fingerprint
  AWAITING_DELIVERY_VERIFICATION --> COMPLETED: Buyer Confirms Receipt + Accepts Delivery + Final Milestone Approved
  IN_PROGRESS --> DISPUTED: Dispute Opened (Unreleased Funds Frozen)
  AWAITING_DELIVERY_VERIFICATION --> DISPUTED: Dispute Opened (Unreleased Funds Frozen)
  DISPUTED --> REFUNDED: Admin Refund Resolution
  DISPUTED --> IN_PROGRESS: Admin Release / Resume Resolution
```
