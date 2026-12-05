# WeaveID Escrow, Matching, Ledger & Financial Audit

## 1. Buyer Matching & Negotiation Floor Verification (Part J §§17–18)
- Product tested: Sambalpuri Ikat cotton saree (`qty=10`, cost `₹2,200`, asking `₹3,500`, floor `₹3,000`, `max_discount=10%`, claim `unverified`).
- **Minimum Permitted Selling Price:** `315,000 paise` (`₹3,150.00`) verified.
- **Original 30-Buyer Directory Match Results:**
  - `WB004`: `FULLY_ELIGIBLE` (`score=100`, `qty=10`, `₹35000.0`)
  - `WB027`: `PARTIAL_QUANTITY_MATCH` (`score=90`, `qty=2`, `₹7000.0`)
  - `WB023`: `CONDITIONAL_MATCH` (`Requires verified handwoven manufacturing proof; current product status is 'unverified'.`)
  - `WB025`: `INELIGIBLE` (`score=0`)
- **Negotiation Offer Enforcement:** `₹2,900`, `₹3,000`, `₹3,149` -> `REJECTED_OUT_OF_BOUNDS`; `₹3,150`, `₹3,300`, `₹3,500` -> `PENDING`.

## 2. Simulated Escrow Lifecycle Balance Trace (`₹35,000` Gross / `5%` Commission)
- **After Funding:** `3500000` paise (`₹35,000.00`)
- **After Yarn Payment M1 (`₹9,975`):** `2502500` paise (`₹25,025.00`)
- **After Weaving Progress M2 (`₹9,975`):** `1505000` paise (`₹15,050.00`)
- **Final Delivery M3 (`₹13,300`) + Commission (`₹1,750`) Settled:** `artisan_released=3325000`, `commission_released=175000`, `final_remaining_balance=0` paise (`₹0.00`)
- **Accounting Invariant (`reconcile_escrow_account`):** `is_balanced=True`, `ledger_integrity_valid=True` (`16` events).

## 3. Escrow Safety & Unauthorized Action Rejections
- Release before funding: HTTP `409`
- Duplicate funding (different key): HTTP `409`
- Negative refund: HTTP `422`
- Excessive refund: HTTP `422`
- Out-of-sequence M2 before M1: HTTP `409`
- Artisan self-approval/release: HTTP `403`
- Duplicate M1 release (different key): HTTP `409`
- Final payment without buyer acceptance: HTTP `409`
- SQLite `UPDATE` & `DELETE` on `transaction_events` aborted by DB triggers; in-memory hash tampering flagged by `verify_events_chain`.
- Dispute Freeze & Refund demo ([financial_reconciliation.json](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/reports/financial_reconciliation.json)): Freeze blocked M2 (`HTTP 409`), `REFUND_UNRELEASED` returned `1,430,000 paise` preserving released `570,000 paise` (`is_balanced=True`).
