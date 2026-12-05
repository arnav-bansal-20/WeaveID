# WeaveID Business Engine & Regression Test Results

- **Run Date:** 2026-12-03
- **Command:** `.\.venv\Scripts\python.exe -m pytest backend\tests -v`
- **Database:** Isolated temporary SQLite database per test (`tmp_path`)
- **Result:** **20 passed, 0 failed** (`18.74s`)

## Phase 4 Tests (`backend/tests/test_business_engines.py` — `7/7 passed`)
1. `test_real_buyer_registration_and_requirements_crud` — **PASSED** (buyer profile, requirement CRUD, cross-buyer `403`, private contact protection on `GET /api/buyers/simulated`)
2. `test_sambalpuri_ikat_matching_and_stale_revalidation` — **PASSED** (`WB004` `100` `FULLY_ELIGIBLE`, `WB027` `90` `PARTIAL_QUANTITY_MATCH`, `WB023` `CONDITIONAL_MATCH`, `WB025` `INELIGIBLE`, stale match `409`)
3. `test_pricing_calculations_and_offer_validation` — **PASSED** (`₹35,000` gross, `₹1,750` commission, `₹33,250` net, `₹22,000` cost, `₹11,250` profit, `₹3,150` floor; `2900`/`3000`/`3149` rejected, `3150`/`3300`/`3500` accepted; private fields hidden from buyers)
4. `test_negotiation_offer_history_and_floor_enforcement` — **PASSED** (`REJECTED_OUT_OF_BOUNDS` history preserved, valid counter/offer acceptance via `PENDING_APPROVAL` -> `EXECUTED`)
5. `test_human_approval_security_expiry_replay_tamper_and_order_inventory` — **PASSED** (buyer acceptance gate, cross-user `403`, expiry `410`, hash-tamper invalidation `409`, idempotent execution, replay block `409`, stock reservation `10->4` and cancellation release `4->10`)
6. `test_concurrent_order_confirmations_prevent_overselling` — **PASSED** (`ThreadPoolExecutor` 2 concurrent confirmations of 6 units against 10 stock -> `[200, 409]`, `available_stock=4`, `reserved_stock=6`)
7. `test_simulated_outreach_and_ai_context_privacy` — **PASSED** (outreach approval & `SIMULATED_SENT`, no floor/cost leaked to outreach or AI context, voice proposal staged as `PENDING_APPROVAL`)

## Regression Suites (`13/13 passed`)
- `backend/tests/test_fabric_fingerprinting.py`: **4/4 PASSED**
- `backend/tests/test_weaveid_backend.py`: **9/9 PASSED**
