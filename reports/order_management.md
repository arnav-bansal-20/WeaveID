# WeaveID Order Management & Atomic Inventory

## Order State Machine
Valid transitions enforced in `backend/app/services/order_engine.py`:
- `DRAFT` → `PENDING_APPROVAL` | `CANCELLED`
- `PENDING_APPROVAL` → `CONFIRMED` | `CANCELLED`
- `CONFIRMED` → `AWAITING_ESCROW` | `IN_PRODUCTION` | `CANCELLED`
- `AWAITING_ESCROW` → `IN_PRODUCTION` | `CANCELLED`
- `IN_PRODUCTION` → `READY_FOR_DISPATCH` | `DISPUTED`
- `READY_FOR_DISPATCH` → `DISPATCHED` | `DISPUTED`
- `DISPATCHED` → `DELIVERED` | `DISPUTED`
- `DELIVERED` → `COMPLETED` | `DISPUTED`
- `COMPLETED`, `CANCELLED`, `DISPUTED` → terminal states in Phase 4.

## Atomic Inventory & Acceptance Safeguards
- Orders start in `DRAFT` with **zero** stock reserved until explicit confirmation approval executes.
- Simulated buyers require explicit `simulated_buyer_accepted` / `POST /api/orders/{id}/accept-simulated`; real buyers require authenticated `POST /api/orders/{id}/accept`.
- On `order_confirmation` approval, inventory is reserved atomically via conditional SQL (`UPDATE product_inventory SET available_stock = available_stock - qty, reserved_stock = reserved_stock + qty WHERE product_id = :pid AND available_stock >= :qty`), preventing concurrent overselling.
- Cancelling a `CONFIRMED` or `AWAITING_ESCROW` order atomically restores `available_stock` and decrements `reserved_stock`, appending an `OrderEvent`.
