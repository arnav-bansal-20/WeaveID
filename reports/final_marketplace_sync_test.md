# WeaveID — Final Seller-to-Buyer Marketplace Synchronization Test Report

## 1. Dual-Session Architecture
- Both Seller (`/seller`) and Buyer (`/buyer`) portals read/write the same SQLite database (`backend/weaveid.db`) via FastAPI endpoints (`POST /api/products`, `POST /api/products/{id}/images`, `PATCH /api/products/{id}`, `DELETE /api/products/{id}`, `GET /api/products`, `GET /api/products/{id}`).
- Open Buyer sessions (`BuyerHomePage`, `BuyerCataloguePage`, `BuyerProductDetailPage`) poll every `4,000 ms` (`refetchInterval: 4000`) and refetch on window focus.

## 2. Executed Verification Results (`PASS`)
- **Backend Lifecycle (`test_phase10_catalogue_and_sync.py`):**
  1. Seller created draft listing + uploaded PNG photo -> Buyer `GET /api/products` omitted it and `GET /api/products/{id}` returned `403`.
  2. Seller explicitly approved `publish_listing` -> Buyer feed showed listing immediately (`asking_price_paise=450000`, `available_stock=6`), with zero cost/floor fields exposed.
  3. Seller updated price (`490000`) & stock (`3`) -> Buyer detail reflected exact values immediately.
  4. Seller unpublished (`listing_status="draft"`) -> Buyer feed excluded it and `GET /api/products/{id}` returned `403`.
- **Dual-Context Playwright E2E (`phase10_marketplace_sync.spec.ts` — Desktop & Mobile Chrome):**
  - Opened simultaneous `sellerContext` and `buyerContext`:
    - Seller uploaded image, completed 13-step listing, published via `Publish Product`.
    - Open `buyerPage` on `/buyer` automatically rendered the new product under **Newly Listed Products** (`₹4,200`, `Available Stock: 7`, `View Details`, `Add to Cart`, `Buy Now`, `Negotiate Price`, `Ask AI`).
    - Buyer opened detail page, tested Ask AI (`product_id` verified), and submitted negotiation offer (`₹4,000`).
    - Seller saw buyer negotiation on `/seller/negotiations`, edited price to `₹4,800` and stock to `4` -> open `buyerPage` auto-updated to `₹4,800` and `Available Stock: 4`.
    - Seller clicked `Unpublish` -> `buyerPage` updated to `Listing Unavailable` and `/buyer` removed it cleanly.
