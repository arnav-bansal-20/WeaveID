# WeaveID — Final Financial Reconciliation, Pricing & Escrow Audit

## 1. Sambalpuri Ikat Negotiation Floor Verification (`PASS`)
- **Demo Parameters:** Qty `10`, Production Cost `₹2,200` (`220,000` paise), Asking Price `₹3,500` (`350,000` paise), Minimum Acceptable Price `₹3,000` (`300,000` paise), Max Discount `10%`.
- **Verified Backend Formula (`compute_minimum_permitted_price_paise`):** `max(300000, ceil(350000 * 0.90)) = 315000` paise (`₹3,150.00`).
- **Offer Validation Matrix:**
  - `₹2,900`: Rejected (`False`)
  - `₹3,000`: Rejected (`False`)
  - `₹3,149`: Rejected (`False`)
  - `₹3,150`: Accepted (`True`)
  - `₹3,300`: Accepted (`True`)
  - `₹3,500`: Accepted (`True`)

## 2. Simulated 30–30–40 Milestone Escrow Reconciliation (`PASS`)
- **Gross Order Value:** `10 × ₹3,500 = ₹35,000.00` (`3,500,000` paise)
- **Platform Commission (`5%` / `500 bps`):** `₹1,750.00` (`175,000` paise)
- **Artisan Entitlement:** `₹33,250.00` (`3,325,000` paise)
- **Production Cost & Net Profit Estimate:** Cost `₹22,000.00`; Estimated Artisan Profit before extra expenses `₹11,250.00`.
- **Milestone Allocation (`DEFAULT_MILESTONE_SPEC` 30-30-40):**
  - Milestone 1 — Yarn and raw materials (`30%`): `₹9,975.00`
  - Milestone 2 — Weaving progress (`30%`): `₹9,975.00`
  - Milestone 3 — Final delivery (`40%`): `₹13,300.00`
  - Sum: `₹9,975 + ₹9,975 + ₹13,300 = ₹33,250.00` (exact paise match).
- **Ledger Integrity:** `transaction_events` is SHA-256 hash-chained and append-only; `reconcile_escrow_account` verifies `total_funded = remaining_balance + artisan_released + commission_released + refunded`. All escrow operations operate strictly in simulated mode (`is_simulated=true`).
