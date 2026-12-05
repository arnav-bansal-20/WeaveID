# WeaveID Dispute Resolution Workflow

## Triggering & Immediate Freeze

Any order participant (`buyer`, `artisan`, or `admin`) may raise a dispute on an active funded/in-progress order via `POST /api/orders/{order_id}/disputes`:
1. `Dispute` record created with status `OPEN`.
2. `EscrowAccount.status` transitions to `DISPUTED`.
3. All `UNRELEASED` milestones transition to `FROZEN` (previously `RELEASED` payouts are preserved untouched).
4. `LocalNotification` alerts are persisted for both artisan and buyer users.
5. `DISPUTE_OPENED` event appended to `transaction_events`.
6. Subsequent milestone evidence uploads, approval requests, and payout releases return `HTTP 409 Conflict` while frozen.

## Evidence Submission

Both participants can submit explanations and SHA-256 hashed image/PDF/text attachments via `POST /api/disputes/{dispute_id}/evidence` (`DISPUTE_EVIDENCE_SUBMITTED` logged in ledger).

## Admin-Only Resolution Outcomes (`POST /api/disputes/{dispute_id}/resolve`)

Only authenticated `admin` users can resolve a dispute (`non-admin -> HTTP 403 Forbidden`):
1. `RESUME_WORKFLOW` — Unfreezes milestones back to their prior workflow stage (`UNDER_REVIEW`, `EVIDENCE_SUBMITTED`, `AVAILABLE`, or `LOCKED`) and restores escrow status (`AWAITING_DELIVERY_VERIFICATION` or `IN_PROGRESS`).
2. `REFUND_UNRELEASED` — Refunds `remaining_balance_paise` in full to the simulated buyer, marks unreleased milestones `CANCELLED`, restores reserved product inventory to `available_stock`, marks escrow `REFUNDED` (if zero released) or `PARTIALLY_REFUNDED` (if earlier milestones were released), and logs `REFUND_ISSUED`.
3. `PARTIAL_ALLOCATION` — Validates exact allocation `refund_to_buyer_paise + release_to_artisan_paise + commission_paise <= remaining_balance_paise`, disburses each portion cleanly, records corresponding ledger events (`PROGRESS_PAYMENT_RELEASED`, `COMMISSION_RELEASED`, `REFUND_ISSUED`), closes the dispute (`CLOSED`), and verifies `reconcile_escrow_account()["is_balanced"] == True`.
