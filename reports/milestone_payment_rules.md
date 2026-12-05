# WeaveID Milestone Payment Rules

## Commission & Entitlement Split

- Gross Order Value (`total_order_amount_paise`): Integer paise agreed on confirmed `Order`.
- Configurable Platform Commission (`commission_rate_bps`): Default `500 bps` (`5.00%`), snapshotted from the confirmed order (`platform_commission_paise`).
- Artisan Entitlement (`artisan_entitlement_paise`): `total_order_amount_paise - platform_commission_paise`.
  - **Platform commission is held inside escrow until final settlement** (`FINAL_DELIVERY` release or dispute `PARTIAL_ALLOCATION`), ensuring buyer/artisan funds are never prematurely skimmed.

## Default 3-Milestone Configuration

| Sequence | Type | Allocation | Example (₹35,000 Gross / ₹33,250 Net) | Required Evidence |
| --- | --- | --- | --- | --- |
| 1 | `YARN_AND_RAW_MATERIALS` | 30% | `997,500 paise` (`₹9,975.00`) | `raw_material_photo` |
| 2 | `WEAVING_PROGRESS` | 30% | `997,500 paise` (`₹9,975.00`) | `weaving_progress_photo` |
| 3 | `FINAL_DELIVERY` | 40% | `1,330,000 paise` (`₹13,300.00`) | `delivery_verification_photo` |

## Integer Rounding Rule

`compute_milestone_amounts(entitlement_paise, specs)` in [escrow_service.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/services/escrow_service.py) validates that milestone percentages are positive and sum to `100`, computes floor division `(entitlement_paise * pct) // 100` for milestones `1 .. N-1`, and assigns `entitlement_paise - sum(previous)` to the final milestone so `sum(milestones) == artisan_entitlement_paise` exactly.

## Hard Enforcement Guards

1. **Sequential Lock:** Milestone `k` cannot be approved or released until all milestones `< k` have `release_status == "RELEASED"`.
2. **Evidence Requirement:** `evidence_submission_status` must be `SUBMITTED` or `APPROVED` before requesting payout approval.
3. **Final Delivery Gate:** Milestone `FINAL_DELIVERY` requires `OrderDelivery.receipt_confirmed == True`, `delivery_accepted == True`, and (`verification_status == "MATCH"` OR `manual_review_outcome == "APPROVED_MANUAL_REVIEW"`).
4. **No Artisan Self-Approval:** `_resolve_milestone_approving_user_id` restricts milestone approval to the real buyer or an authorized non-artisan admin reviewer (for `WB001`–`WB030` simulated buyers).
5. **Optimistic Locking & Idempotency:** Conditional SQL `UPDATE ... WHERE release_status = 'UNRELEASED' AND record_version = ...` prevents concurrent double-payouts; idempotency keys support safe retries.
