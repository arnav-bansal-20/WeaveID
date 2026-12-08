# WeaveID Database Integrity Report

- **Database File:** `backend/weaveid.db` (`675840 bytes`)
- **Alembic Revision:** `['d2c24bc2cbca']` (`head` verified)
- **PRAGMA integrity_check:** `['ok']`
- **PRAGMA foreign_key_check violations:** `0`
- **Total Tables:** `31` (`30` application tables + `alembic_version`)
- **SQLite Append-Only Triggers:** `2` (`trg_transaction_events_no_update`, `trg_transaction_events_no_delete`)

## Current Seeded Row Counts (`backend/weaveid.db`)

| Table | Rows |
| --- | ---: |
| `alembic_version` | 1 |
| `approval_decisions` | 0 |
| `approval_requests` | 0 |
| `artisan_profiles` | 0 |
| `buyer_matches` | 0 |
| `buyer_profiles` | 30 |
| `buyer_requirements` | 30 |
| `catalogue_items` | 123 |
| `conversation_messages` | 0 |
| `conversation_sessions` | 0 |
| `dispute_evidences` | 0 |
| `disputes` | 0 |
| `escrow_accounts` | 0 |
| `escrow_milestones` | 0 |
| `fabric_fingerprints` | 0 |
| `local_notifications` | 0 |
| `milestone_evidences` | 0 |
| `negotiation_offers` | 0 |
| `negotiations` | 0 |
| `order_deliveries` | 0 |
| `order_events` | 0 |
| `order_items` | 0 |
| `orders` | 0 |
| `product_images` | 0 |
| `product_inventory` | 0 |
| `products` | 0 |
| `roles` | 3 |
| `simulated_outreaches` | 0 |
| `transaction_events` | 0 |
| `users` | 0 |
| `verification_records` | 0 |

## Findings
- Zero orphan rows or broken FK links detected.
- All monetary columns use integer `*_paise` (`Integer`), percentages use `Numeric(5, 2)` or `commission_rate_bps` (`Integer`), timestamps use UTC `DateTime(timezone=True)`.
- Isolated temporary DB verification confirmed `BEFORE UPDATE` and `BEFORE DELETE` triggers abort mutations on `transaction_events`.
