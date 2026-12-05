# WeaveID Phase 5 — Simulated Escrow Architecture

## Overview

WeaveID implements a **simulated milestone-based escrow and payment protection architecture** (`is_simulated=true`) designed for handloom and rural textile artisan supply chains. No real banking rails, UPI handles, card tokens, or external payment gateways are connected. All monetary amounts are stored as exact **integer paise** (`1 INR = 100 paise`) to prevent floating-point rounding drift.

## Key Architectural Principles

1. **Simulation Transparency:** Every `EscrowAccount`, `TransactionEvent`, API response, and `/escrow-demo` banner explicitly carries `is_simulated: true`.
2. **Backend-Enforced Financial Logic:** The FastAPI backend exclusively controls escrow creation, simulated funding, milestone state transitions, evidence gating, approval validation, commission calculation, refund calculation, and ledger appends. AI agents (Lyzr Core & Voice) only read sanitized DB summaries and never execute payments.
3. **Integer Paise Precision & Accounting Invariant:**
   `total_funded_paise == remaining_balance_paise + total_released_artisan_paise + total_commission_released_paise + total_refunded_paise`
   Every financial mutation validates `reconcile_escrow_account()` inside the database transaction and rolls back on discrepancy.
4. **Role-Based Separation of Duties:**
   - **Buyers** fund escrow, review milestone evidence, confirm delivery receipt, approve/reject milestone payouts, and accept deliveries.
   - **Artisans** submit milestone evidence and dispatch goods with locked fabric fingerprints, but **cannot** fund escrow, approve their own payouts, or resolve disputes.
   - **Admins** resolve frozen disputes (`RESUME_WORKFLOW`, `REFUND_UNRELEASED`, `PARTIAL_ALLOCATION`), review simulated buyer (`WB001`–`WB030`) milestones, and issue direct refunds.
5. **Fabric Fingerprint Delivery Gate:** Dispatch binds a registered `FabricFingerprint` (`fingerprint_locked=true`), and final delivery milestone approval requires buyer receipt confirmation, delivery acceptance, and either `MATCH` or explicit buyer manual review confirmation (`APPROVED_MANUAL_REVIEW`).

## Core Modules

- Models: [escrow.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/models/escrow.py), [ai_approval.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/models/ai_approval.py)
- Services: [escrow_service.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/services/escrow_service.py), [ledger_service.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/services/ledger_service.py), [delivery_service.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/services/delivery_service.py), [dispute_service.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/services/dispute_service.py)
- Routers: [escrow.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/routers/escrow.py), [delivery.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/routers/delivery.py), [disputes.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/routers/disputes.py), [chat.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/routers/chat.py)
