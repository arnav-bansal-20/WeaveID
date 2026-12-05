# WeaveID Phase 5 — Escrow, Ledger & Dispute Test Results

**Command:** `.\.venv\Scripts\python.exe -m pytest backend\tests -v`
**Result:** **26 passed in 31.01s** (0 failed, 0 skipped; isolated temporary SQLite databases & temporary storage directories; external Lyzr API calls mocked via `MockLyzrClient` during automated unit tests).

## Phase 5 Test Suite (`backend/tests/test_escrow_ledger_disputes.py`)

| Test Case | Outcome | Verified Behaviors |
| --- | --- | --- |
| `test_escrow_creation_commission_rounding_and_duplicates` | PASSED | Blocks escrow creation on `DRAFT` orders (`409`), enforces `5%` commission (`175,000 paise`) + `30/30/40` split (`997,500` / `997,500` / `1,330,000 paise`) on ₹35,000 order, rejects invalid milestone sum (`422`), prevents duplicate escrows (`409`), assigns integer rounding remainder deterministically (`100,003 -> [30000, 30000, 40003]`). |
| `test_funding_auth_validation_idempotency_and_milestone_sequence` | PASSED | Blocks artisan/outsider funding (`403`), enforces `buyer_confirmed=True` (`409`) and exact amount (`422`), supports idempotent funding replay, rejects mismatched idempotency keys (`409`), enforces sequential unlock (blocks M2 before M1), handles evidence rejection & resubmission, prevents artisan self-review/self-approval (`403`), blocks expired `ApprovalRequest` release, and prevents concurrent double-payouts (`ThreadPoolExecutor`). |
| `test_full_sambalpuri_lifecycle_commission_delivery_earnings_and_simulated_buyer` | PASSED | Executes full M1 -> M2 -> dispatch (with locked `fingerprint_id`) -> delivery confirm -> CV fabric verification -> accept -> M3 + `5%` commission payout -> `COMPLETED` order & inventory conversion (`reserved -> sold`), validates `reconcile_escrow_account` & `verify_ledger_integrity`, verifies `GET /api/artisans/me/earnings` & `GET /api/buyers/me/transactions`, and guarantees `WB004` simulated buyer milestone approvals never assign the artisan as approver. |
| `test_delivery_fingerprint_blocking_outcomes` | PASSED | Confirms identical byte photo returns `POSSIBLE_REUSED_IMAGE` and blocks delivery acceptance (`409`), and mismatched/blurred images block delivery acceptance until manual buyer/admin override. |
| `test_dispute_freeze_resolution_refund_and_ledger_append_only_integrity` | PASSED | Verifies buyer dispute freezes unreleased milestones (`409` on milestone evidence), creates `LocalNotification` entries, blocks non-admin resolution (`403`), validates admin `PARTIAL_ALLOCATION` reconciliation (`870,000 + 100,000 + 1,030,000 == 2,000,000`), confirms SQLite `BEFORE UPDATE` & `BEFORE DELETE` abort triggers on `transaction_events`, and confirms `verify_events_chain()` detects hash tampering. |
| `test_ai_escrow_context_and_voice_financial_query` | PASSED | Confirms `POST /api/chat` injects sanitized real escrow balances (omitting floor/cost secrets), and `POST /api/chat/voice-financial-query` enforces participant auth (`403` for outsiders) and returns verified DB figures. |

## Regression Suites (Phases 2–4)

- `backend/tests/test_weaveid_backend.py`: **9 passed** (health, SQLite FK/Alembic, auth, all 123 `.webp` catalogue routes, artisan/product privacy & uploads, floor rules, chat/voice session isolation, 30 simulated buyers).
- `backend/tests/test_fabric_fingerprinting.py`: **4 passed** (preprocessing, SIFT/ORB/RANSAC, DINOv2 + FAISS, end-to-end fingerprint API).
- `backend/tests/test_business_engines.py`: **7 passed** (buyer requirements CRUD, Sambalpuri buyer matching, pricing calculations, negotiation floor & history, approval expiry/tamper/replay, concurrent stock locking, outreach/AI privacy).

## Demonstration Run Results ([financial_reconciliation.json](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/reports/financial_reconciliation.json))

1. **Sambalpuri Ikat Order (`₹35,000.00` = `3,500,000 paise`):**
   - Commission (`5%`): `175,000 paise` (`₹1,750.00`) | Artisan Entitlement: `3,325,000 paise` (`₹33,250.00`)
   - Milestones Released: M1 `997,500` + M2 `997,500` + M3 `1,330,000` (`status: RELEASED`)
   - Delivery Verification: `outcome: "MATCH"`, `similarity_score: 0.9968`
   - Final Status: `COMPLETED`, `remaining_balance_paise: 0`, `is_balanced: true`, `ledger_events_count: 20`, `ledger_integrity.is_valid: true`
2. **Dispute Freeze & Unreleased Refund (`₹20,000.00` = `2,000,000 paise`):**
   - M1 Released: `570,000 paise` (`₹5,700.00`) | Blocked M2 approval while `DISPUTED`: `HTTP 409`
   - Admin Resolution: `REFUND_UNRELEASED` -> `total_refunded_paise: 1,430,000` (`₹14,300.00`), `dispute_status: "CLOSED"`, escrow status `PARTIALLY_REFUNDED`
   - Remaining Balance: `0`, `is_balanced: true`, `ledger_events_count: 10`, `ledger_integrity.is_valid: true`
