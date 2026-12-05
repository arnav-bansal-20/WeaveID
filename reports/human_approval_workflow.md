# WeaveID Human-in-the-Loop Approval Workflow

## Supported Approval Actions
`publish_listing`, `price_change`, `buyer_outreach`, `negotiated_offer_acceptance`, `order_confirmation`, `delivery_commitment`, `escrow_milestone`, `payment_release`, `share_contact_info`.

## Status Lifecycle
`PENDING_APPROVAL` → `APPROVED` → `EXECUTED` (or `REJECTED`, `EXPIRED`, `CANCELLED`, `EXECUTION_FAILED`).

## Security & Replay Protections
- **Designated Approver Enforcement:** Only `approving_user_id` can approve/reject/request changes (`403` for other users).
- **Payload Version Binding:** `record_version_hash` (SHA-256 of action, user, product, buyer, negotiation, offer, quantity, unit price, total value, and conditions) is recomputed at execution time; modified order/offer terms automatically cancel/invalidate stale approvals (`409`).
- **Expiry & Replay Prevention:** Expired approvals transition to `EXPIRED` (`410 Gone`). Already executed approvals cannot re-execute (`409`), and `idempotency_key` deduplicates retries.
- **Audit Log:** Every decision appends an immutable row to `approval_decisions`.
- **Voice & AI Boundary:** Spoken proposals stage a `PENDING_APPROVAL` card via `POST /api/chat/voice-proposal`; conversational AI text alone never executes actions.
