# WeaveID Negotiation Engine

## Architecture & Immutability
- **Models:** `Negotiation` + append-only `NegotiationOffer` (`negotiation_offers` table). Previous offers are never overwritten.
- **Endpoints:** `POST /api/negotiations`, `GET /api/negotiations`, `GET /api/negotiations/{id}`, `POST /api/negotiations/{id}/offers`, `POST /api/negotiations/{id}/counteroffer`, `POST /api/negotiations/{id}/request-acceptance`, `POST /api/negotiations/{id}/reject`, `GET /api/negotiations/{id}/history`.

## Safety & Pricing Rules
- Minimum permitted price (`max(floor, ceil(asking * (1 - max_discount/100)))`) is enforced on every buyer offer and artisan counteroffer.
- Out-of-bounds buyer offers (`< min_permitted`) are recorded immutably as `REJECTED_OUT_OF_BOUNDS` without disclosing the artisan's floor price, cost, or max discount.
- Requested quantity cannot exceed `available_stock`.
- AI suggestions cannot accept an offer; `request-acceptance` creates a `PENDING_APPROVAL` record requiring explicit authenticated artisan approval.
