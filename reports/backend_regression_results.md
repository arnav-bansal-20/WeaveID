# WeaveID Phase 7 — Backend Regression Results

## 1. Execution Summary
- **Command Executed (After Final Code Edits):** `.\.venv\Scripts\python.exe -m pytest backend\tests -v`
- **Outcome:** **32 passed, 0 failed, 0 skipped, 0 warnings in 34.79s**
- **Environment Isolation:** Uses isolated temporary SQLite test databases + monkeypatched temporary storage directories per test (`tests/conftest.py`) and mocked/stubbed external Lyzr calls where noted so credits and `backend/weaveid.db` are completely preserved.

## 2. Module Breakdown
| Test File | Tests Passed | Core Coverage Verified |
| --- | --- | --- |
| `backend/tests/test_weaveid_backend.py` | 9 | `/health`, 123 catalogue items, 30 simulated buyers, SQLite FKs & Alembic migration `d2c24bc2cbca`, JWT auth, admin block, ownership/privacy, pricing floor, AI chat & voice isolation |
| `backend/tests/test_fabric_fingerprinting.py` | 4 | Blur/dark/small/EXIF preprocessing, SIFT/ORB/RANSAC geometric verification, DINOv2 + FAISS vector index, end-to-end fingerprint auth & history |
| `backend/tests/test_business_engines.py` | 7 | Buyer requirements CRUD, Sambalpuri Ikat matching & staleness invalidation, pricing math, negotiation offer history & floor guard, approval expiry/replay/tamper protection, concurrent oversell prevention, outreach & AI privacy |
| `backend/tests/test_escrow_ledger_disputes.py` | 6 | Commission rounding, idempotent funding & sequential milestones, full Sambalpuri lifecycle + simulated buyer, delivery verification gates, dispute freeze/refund + hash-chained append-only ledger integrity, AI escrow context & `voice-financial-query` |
| `backend/tests/test_phase5_5_audit_fixes.py` | 4 | Production default JWT rejection, chat/negotiation IDOR & voice-proposal allowlist guards, cancel-order escrow sync & notifications, complete 25-step E2E & cross-tenant authz matrix |
| `backend/tests/test_phase6_backend_extensions.py` | 1 | `GET /api/products` filters, `GET /api/fingerprints/{id}/image` buyer/seller authz, enriched `OrderResponse`, role-aware chat persona, `POST /api/chat/analyze-image` |
| `backend/tests/test_phase7_fullstack_verification.py` | 1 | `10 x ₹3,500 = ₹35,000` (`5% = ₹1,750`, net `₹33,250`) lifecycle, unauthorized seller self-release `403`, duplicate funding/release idempotency, expired approval rejection (`409`/`410`), unsafe `.exe` upload `400`, IDOR `403`s, duplicate/overlap/different/poor-quality CV outcomes, non-auto-release enforcement, dispute freeze & ledger reconciliation |
| **Total** | **32** | **100% Passing** |
