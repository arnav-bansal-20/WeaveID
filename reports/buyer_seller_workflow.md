# WeaveID Phase 6 — Buyer & Seller Workflow Documentation

## 1. Entry, Multilingual Experience & Showcase
- **Landing Page (`/`) & Language Switcher:** Users select from **12 Indian languages** (`en`, `hi`, `kn`, `ta`, `te`, `ml`, `mr`, `bn`, `gu`, `pa`, `or`, `as`) in the header. Choosing **"Shop as Buyer"** navigates to `/register?role=buyer`; **"Sell as Artisan"** navigates to `/register?role=artisan`.
- **2,000 ms Heritage Slideshow (`HeroSlideshow.tsx`):** Featured prominently on `/` and `/buyer`, rotating across diverse catalogue collections (`SLIDE_INTERVAL_MS = 2000`) while automatically pausing on hover, keyboard focus, manual slide navigation, or OS `prefers-reduced-motion: reduce`.

## 2. Rural Seller (Artisan) Workflow (`/seller/*`)
1. **Home (`/seller`):** Voice-first greeting banner (`Namaste, <Name>`), live embedded `AiAssistantWidget`, and **6 oversized action cards**: *Sell a Product*, *Find Buyers*, *My Orders*, *My Money*, *Register Cloth*, *Approvals*. Mobile displays a fixed 4-tab bottom navigation (`Home`, `Talk`, `Upload`, `Profile`).
2. **Voice/Text Product Listing (`/seller/products/new`):** Walks the artisan through 13 conversational slots (name, category, fabric, weave style, quantity, colour, cost floor/minimum price/asking price/max discount, dispatch days, region, manufacturing claim), supports multi-photo upload, and creates a `DRAFT` (`POST /api/products`) requiring explicit button approval (`listing_status = "PUBLISHED"` via `PATCH /api/products/{id}`).
3. **Register Fabric Fingerprint (`/verify`):** Artisan selects a product and uploads a raw macro photograph of a distinctive weave/border/pallu swatch (`POST /api/fingerprints/register`), obtaining a Fingerprint ID (`piece_code`).
4. **Buyer Matching & Negotiations (`/seller/buyers`, `/seller/negotiations`):** Run compatibility scoring across registered & simulated buyers (`WB001`–`WB030`), respond with floor-protected counteroffers, and create human-approval cards (`/api/negotiations/{id}/request-acceptance`).
5. **Order Confirmation, Dispatch & Escrow Milestones (`/seller/orders`, `/seller/escrow/:id`, `/seller/approvals`):**
   - Confirm incoming buyer orders (`requestConfirmation` -> explicit `approve` card).
   - Attach the registered Fabric Fingerprint + tracking reference and dispatch shipment (`POST /api/orders/{id}/dispatch`).
   - Submit milestone progress notes & evidence (`POST /api/escrow/{id}/milestones/{m}/evidence` + `/submit`) and inspect commission/net receipts on `/seller/money`.

## 3. Buyer Workflow (`/buyer/*`)
1. **Catalogue & Marketplace (`/buyer/catalogue`):** Switch cleanly between the **123-item Reference Catalogue** and **Purchasable Artisan Listings** with keyword search and category/region/max-price filters. Seller-private cost/floor fields are omitted from all buyer responses and views.
2. **Product Detail & Order Request (`/buyer/products/:id`):** Inspect listing photos, artisan claim transparency badge, pricing, quantity selector, `Add to Cart`, or immediate `Request Order` (`POST /api/orders`) + optional `Start Price Negotiation` (`POST /api/negotiations`).
3. **AI Shopping & Photo Match Assistant (`/buyer/assistant`):** Chat in regional languages, upload a garment inspiration photo (`POST /api/chat/analyze-image`) for matching listings/catalogue items, or query real SQLite order/escrow status.
4. **Escrow Funding, Delivery Verification & Acceptance (`/buyer/orders/:id`, `/buyer/escrow/:id`, `/verify`):**
   - Once an order reaches `CONFIRMED`, Buyer creates & funds the simulated milestone escrow (`POST /api/orders/{id}/escrow`, `POST /api/escrow/{id}/fund`).
   - Upon parcel arrival, Buyer confirms receipt and uploads a verification cloth photograph to `Verification Centre` (`/verify?orderId=...` -> `POST /api/orders/{id}/delivery/verify`).
   - Backend runs SIFT + ORB + RANSAC + DINOv2 + SHA-256 duplicate checks and returns one of `MATCH`, `MISMATCH`, `UNCERTAIN`, `INSUFFICIENT_IMAGE_QUALITY`, or `POSSIBLE_REUSED_IMAGE` along with an authorized reference swatch preview (`/api/fingerprints/{id}/image`).
   - On `MATCH` (or explicitly logged manual review override), Buyer triggers delivery acceptance and final milestone release, or opens a protected escrow freeze dispute (`/buyer/disputes`).
