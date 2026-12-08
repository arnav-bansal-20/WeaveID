# WeaveID End-to-End Integration & Automated Test Results

## Automated Pytest Suite (After All Phase 5.5 Fixes)
- **Command:** `.\.venv\Scripts\python.exe -m pytest backend	ests -v`
- **Result:** **30 passed, 0 failed, 0 skipped in 31.71s**
  - `test_weaveid_backend.py`: 9 passed
  - `test_fabric_fingerprinting.py`: 4 passed
  - `test_business_engines.py`: 7 passed
  - `test_escrow_ledger_disputes.py`: 6 passed
  - `test_phase5_5_audit_fixes.py`: 4 passed (security IDOR & voice-proposal fixes, prod JWT guard, order-cancel escrow sync, `/api/notifications`, 5-actor authz & 25-step E2E)

## 25-Step End-to-End Business Lifecycle Verification (`test_complete_25_step_e2e_and_object_authz_matrix` + `audit_comprehensive_checks.py`)
1. Artisan registration (`POST /api/auth/register`) -> Product creation (`10 x ₹3,500`) -> Image upload -> Pricing check (`₹3,150` floor) -> Listing approval (`publish_listing`) -> Buyer matching (`WB004`, `WB027`, `WB023`, `WB025`) -> Negotiation (`2900/3000/3149` rejected, `3500` accepted) -> Offer approval -> Order confirmation -> Inventory reservation -> Simulated escrow creation -> Buyer funding (`₹35,000`) -> Yarn evidence/approval/release (`₹9,975`, rem `₹25,025`) -> Progress evidence/approval/release (`₹9,975`, rem `₹15,050`) -> Fabric fingerprint registration (`faiss-cpu` + `dinov2-small`) -> Order dispatch (locked `fingerprint_id`) -> Buyer delivery confirmation -> Delivery fabric verify (`MATCH`) -> Delivery acceptance -> Final M3 release (`₹13,300`) -> Commission release (`₹1,750`) -> Order status `COMPLETED` (`reserved=0, sold=10`) -> Ledger integrity `True` & reconciliation `True`.
- **Simulated / External Scope:** Monetary settlement uses simulated balances (`is_simulated=true`), Lyzr Core/Voice calls in unit tests use `MockLyzrClient` (live APIs verified separately in `ai_integration_audit.md`).
