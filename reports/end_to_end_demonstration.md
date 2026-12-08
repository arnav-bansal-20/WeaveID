# WeaveID Phase 7 — End-to-End Demonstration Walkthrough & Seed Guide

## 1. Demonstration Startup (Windows)
Run from the workspace root `c:\Users\Aaditya Bhaduriya\OneDrive\Desktop\WeaveID`:
```bat
start_weaveid.bat
```
- **Web Application URL:** http://127.0.0.1:5173/
- **Backend OpenAPI / Swagger Docs:** http://127.0.0.1:8000/docs
- **Clean Shutdown (leaves unrelated apps untouched):**
```bat
stop_weaveid.bat
```

*(Note: Demonstration data has already been seeded safely into `backend/weaveid.db` via the idempotent script `.\.venv\Scripts\python.exe -m backend.scripts.seed_demo`.)*

## 2. Demonstration Accounts & Records Pre-Seeded
| Account Role | Email | Password | Portal Target |
| --- | --- | --- | --- |
| **Demo Seller (Weaver)** | `demo.seller@weaveid.in` | `DemoSeller!2026` | `/seller` |
| **Demo Buyer (Boutique)** | `demo.buyer@weaveid.in` | `DemoBuyer!2026` | `/buyer` |

### Seeded Records Included (`[Demo Sample]` Clearly Labelled)
1. **Demo Product 1:** `[Demo Sample] Sambalpuri Ikat Cotton Saree` — `20` initial stock (`10` reserved/ordered, `10` remaining), asking price `₹3,500` (`350000` paise), `manufacturing_claim = "unverified"`, using `datasets/HandloomGCN` cloth sample photography.
2. **Demo Product 2:** `[Demo Sample] Kanjeevaram Zari Silk Saree` — `8` stock, asking price `₹8,500`, paired with an open buyer negotiation (`3` sarees @ `₹8,000`) and a live `PENDING_APPROVAL` card ready on `/seller/approvals`.
3. **Demo Order & Simulated Escrow (`10 × ₹3,500 = ₹35,000`):**
   - Order Code: **`WVID-F543AA47`** (`product_id=1`, `qty=10`, `total=₹35,000`, `commission (5%)=₹1,750`, `artisan entitlement=₹33,250`).
   - Simulated Escrow `#1` (`status=FUNDED`, `is_simulated=true`): Milestone 1 (`Yarn and raw materials`, `30%`, `₹9,975.00`, `AVAILABLE`), Milestone 2 (`Weaving progress`, `30%`, `₹9,975.00`, `LOCKED`), Milestone 3 (`Final delivery`, `40%`, `₹13,300.00`, `LOCKED`).
4. **Demo Reference Swatch (`DEMO-SAMB-01`, `fingerprint_id=1`):** Registered cleanly on Product 1 with **zero fabricated `VerificationRecord` matches** so presenters can run genuine verification live.

## 3. Recommended Live College Demonstration Script (5–7 Minutes)
1. **Landing & Multilingual Switch (`/`, `30s`):** Highlight maroon-and-ivory handloom theme, switch English <-> Hindi/Regional script, showcase 123-item Indian textile diversity.
2. **Buyer Showcase (`/buyer`, `demo.buyer@weaveid.in`, `90s`):** Watch `2,000 ms` automated collection carousel -> browse `/buyer/catalogue` across Reference Catalogue (`123`) and Purchasable Artisan Listings -> open `Order WVID-F543AA47` (`/buyer/orders`) & inspect `₹35,000` simulated escrow milestones + append-only ledger -> test **AI Shopping Assistant** photo upload (`/buyer/assistant`) or `Check Payment / Escrow Status`.
3. **Seller Rural Experience (`/seller`, `demo.seller@weaveid.in`, `90s`):** Switch to narrow mobile width or normal desktop -> show simple 6-card home & live Voice Assistant -> open `/seller/products/new` (13-step voice/text builder) -> open `/seller/approvals` (show Hindi/regional "Explain in My Language" on the live pending card) -> upload Milestone 1 evidence on `/seller/escrow/1` -> dispatch sample order attaching `DEMO-SAMB-01`.
4. **Shared Fabric Verification Centre (`/verify`, `60s`):** Switch to Buyer -> open **Verify Received Cloth** -> upload exact reference image (`POSSIBLE_REUSED_IMAGE`), different image (`MISMATCH`), or blurry image (`INSUFFICIENT_IMAGE_QUALITY`) -> toggle **Show Advanced Details** to explain SIFT + ORB + RANSAC + DINOv2 while emphasizing CV never auto-releases escrow funds.
