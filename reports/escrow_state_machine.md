# WeaveID Escrow & Milestone State Machine

## Escrow Account States (`EscrowAccount.status`)

Transitions are enforced by `ESCROW_TRANSITIONS` in [escrow_service.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/services/escrow_service.py). Invalid transitions raise `HTTP 409 Conflict`.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> AWAITING_FUNDING : create_escrow_for_order
    CREATED --> CANCELLED : cancel_unfunded
    AWAITING_FUNDING --> FUNDED : buyer_simulated_fund (100%)
    AWAITING_FUNDING --> CANCELLED : refund_unfunded
    FUNDED --> IN_PROGRESS : evidence_submitted / milestone_release
    IN_PROGRESS --> AWAITING_DELIVERY_VERIFICATION : dispatch_with_fingerprint / non_match_verify
    AWAITING_DELIVERY_VERIFICATION --> AWAITING_FINAL_APPROVAL : delivery_accepted
    IN_PROGRESS --> AWAITING_FINAL_APPROVAL : delivery_accepted
    AWAITING_FINAL_APPROVAL --> COMPLETED : final_milestone + commission_released
    FUNDED --> DISPUTED : open_dispute
    IN_PROGRESS --> DISPUTED : open_dispute
    AWAITING_DELIVERY_VERIFICATION --> DISPUTED : open_dispute
    AWAITING_FINAL_APPROVAL --> DISPUTED : open_dispute
    DISPUTED --> IN_PROGRESS : RESUME_WORKFLOW
    DISPUTED --> REFUNDED : REFUND_UNRELEASED (0 released)
    DISPUTED --> PARTIALLY_REFUNDED : PARTIAL_ALLOCATION / partial_refund
    DISPUTED --> COMPLETED : PARTIAL_ALLOCATION (remaining == 0)
```

## Milestone States (`EscrowMilestone.status`)

1. `LOCKED` — Milestone cannot accept evidence or payouts until funded (M1) or previous milestone is released (M2, M3).
2. `AVAILABLE` — Unlocked and ready for artisan evidence submission.
3. `EVIDENCE_SUBMITTED` — Artisan uploaded proof (`MilestoneEvidence`); awaiting buyer submission/review.
4. `UNDER_REVIEW` — Artisan submitted (`POST .../submit`) or buyer approved evidence (`POST .../review`).
5. `REJECTED` — Buyer rejected evidence; artisan can upload revised evidence and resubmit.
6. `PENDING_APPROVAL` — `ApprovalRequest` generated for buyer/admin confirmation.
7. `RELEASED` — Atomic payout executed (`release_status="RELEASED"`), balance decremented, ledger event appended.
8. `FROZEN` — Locked by an active dispute; preserved if already `RELEASED`.
9. `CANCELLED` — Unreleased milestones cancelled upon full escrow refund/closure.
