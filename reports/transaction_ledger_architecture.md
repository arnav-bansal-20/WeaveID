# WeaveID Transaction Ledger Architecture

## Append-Only Design

`transaction_events` in [escrow.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/models/escrow.py) and [d2c24bc2cbca_phase5_escrow_ledger_disputes.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/migrations/versions/d2c24bc2cbca_phase5_escrow_ledger_disputes.py) logs every escrow lifecycle action (`ESCROW_CREATED`, `ESCROW_FUNDED`, `EVIDENCE_SUBMITTED`, `EVIDENCE_REVIEWED`, `MILESTONE_APPROVAL_REQUESTED`, `YARN_PAYMENT_RELEASED`, `PROGRESS_PAYMENT_RELEASED`, `DELIVERY_DISPATCHED`, `DELIVERY_CONFIRMED`, `VERIFICATION_RECORDED`, `DELIVERY_ACCEPTED`, `FINAL_PAYMENT_RELEASED`, `COMMISSION_RELEASED`, `ESCROW_COMPLETED`, `DISPUTE_OPENED`, `DISPUTE_EVIDENCE_SUBMITTED`, `DISPUTE_RESOLVED`, `REFUND_ISSUED`).

### SQLite Database Enforcement
SQLite triggers (`trg_transaction_events_no_update`, `trg_transaction_events_no_delete`) execute `SELECT RAISE(ABORT, ...)` on any `BEFORE UPDATE` or `BEFORE DELETE` against `transaction_events`.

## Tamper-Evident SHA-256 Hash Chaining

Each event stores:
- `event_sequence` (strictly monotonic `1, 2, 3, ...` per `escrow_account_id`)
- `previous_event_hash` (`"0" * 64` for genesis event `#1`, otherwise previous row's `current_event_hash`)
- `current_event_hash` (SHA-256 digest of canonical JSON payload containing `escrow_account_id`, `order_id`, `event_sequence`, `event_type`, `actor_user_id`, `actor_role`, `amount_paise`, `currency`, `previous_balance_paise`, `new_balance_paise`, `related_approval_id`, `related_milestone_id`, `idempotency_key`, `is_simulated`, `payload_summary`, and `previous_event_hash`)

`GET /api/escrow/{escrow_id}/integrity` runs `verify_ledger_integrity()`, checking monotonic sequence numbers, unbroken `previous_event_hash` links, balance continuity (`previous_balance_paise == prior new_balance_paise` for balance-mutating events), and recomputed SHA-256 hashes.

> [!NOTE]
> SHA-256 hash chaining is **tamper-evident** inside local SQLite storage to detect post-hoc row modification; it is **not** presented or claimed as an external distributed blockchain.
