# WeaveID Database Schema

- **Engine:** SQLite (`backend/weaveid.db`) with `PRAGMA foreign_keys=ON` enforced on every connection; schema is PostgreSQL-compatible.
- **Migration Revisions:**
  1. `f35e488f15dc` (`initial_schema`)
  2. `0da88afc3a87` (`phase3_fabric_fingerprinting`)
  3. `2d2722fc6667` (`phase4_business_engines`)
  4. `d2c24bc2cbca` (`phase5_escrow_ledger_disputes` — current head)
- **Monetary Precision:** Integer paise (`*_paise`), commission in basis points (`commission_rate_bps=500` -> `5.00%`), discount percentages in `Numeric(5, 2)`.

## Tables (29 Application Tables + `alembic_version`)
- **Users & Roles:** `roles`, `users`, `artisan_profiles`, `buyer_profiles`
- **Catalogue & Products:** `catalogue_items` (`123`), `products`, `product_images`, `product_inventory` (tracks `available_stock`, `reserved_stock`, `sold_stock`)
- **Matching & Negotiations:** `buyer_requirements` (`30` simulated + real), `buyer_matches` (with score breakdowns & stale snapshot timestamp), `negotiations`, `negotiation_offers` (immutable offer history)
- **Orders:** `orders` (stores commission snapshot, net receipt, approval link, buyer acceptance type, `is_simulated`), `order_items`, `order_events` (append-only state transition log)
- **AI, Approvals & Outreach:** `conversation_sessions`, `conversation_messages`, `approval_requests` (bound by `record_version_hash`, `expires_at`, `idempotency_key`, nullable `escrow_id`/`milestone_id`/`dispute_id`), `approval_decisions` (append-only), `simulated_outreaches`
- **Fabric Authentication:** `fabric_fingerprints`, `verification_records`
- **Simulated Escrow, Delivery & Disputes (Phase 5):** `escrow_accounts`, `escrow_milestones`, `milestone_evidences`, `order_deliveries`, `transaction_events` (SQLite `BEFORE UPDATE` & `BEFORE DELETE` abort triggers + SHA-256 hash chain), `disputes`, `dispute_evidences`, `local_notifications`
