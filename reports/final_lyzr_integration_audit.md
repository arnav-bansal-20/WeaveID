# WeaveID — Final Lyzr Integration & AI Tool Connectivity Audit

## 1. Deployed Agents Verified
- **Core Intelligence Agent:** `WeaveID - Core Intelligence` (`6b10f5b24ff17e921e241164`) -> `POST https://agent-prod.studio.lyzr.ai/v3/inference/chat/`
- **Multilingual Voice Assistant:** `WeaveID - Multilingual Voice Assistant` (`6b10fdf36793953bba764c57`) -> `https://voice-livekit.studio.lyzr.ai/v1/sessions/{start,end}`
- Credentials stay strictly server-side in `.env`; production JS bundle scan confirms zero API keys or `studio.lyzr.ai` endpoints shipped to browser.

## 2. Live Core Agent & Context Test Summary (`12/12` Live HTTP `200` Calls)
- `W003` (`"Which state makes this?"`) -> **Arunachal Pradesh** (illustrative reference disclosed).
- `W001` (`"What is the price of this?"`) -> **₹7,500 INR** (`₹4,500–₹12,500`, `SIMULATED_DEMO_PRICE`), isolated `session_id`, zero bleed from `W003`.
- `W003` (`"Can I buy this right now?"`) -> Accurately reported **No** (`0` live matching artisan listings).
- Live Published Product `#17` -> **₹9,500.00**, **2 units**, **Kanchipuram, Tamil Nadu**.
- Live Order/Escrow `WVID-91D8692A` -> `IN_PRODUCTION`, `FUNDED`, **₹9,500.00** held.
- Live Seller Earnings -> **INR 0.00** released/held (`query_seller_earnings`).
- Live Seller Buyer Matching -> Found **WB020** (`100/100`, simulated, `generate_and_persist_matches`).
- Live Photo Analysis (`/api/chat/analyze-image` with `W003`) -> Pillow RGB telemetry + Arunachal Pradesh match + transparent non-pixel-voice disclosure.
- Live Verification Explanation -> Explained `POSSIBLE_REUSED_IMAGE` SHA-256 duplicate clearly.

## 3. AI Tool Connectivity Classification (Part 12)
| Capability | Classification | Backend Mechanism |
| --- | --- | --- |
| Catalogue search & lookup (`W001`–`W123`) | `FULLY_CONNECTED` | `lookup_catalogue_item` (`ai_context_service.py`) |
| Published Product search / price / stock | `FULLY_CONNECTED` | `lookup_product` + `/api/products` |
| Product creation & listing drafts | `PROPOSAL_ONLY` | Guided 13-step UI + `/api/products` draft + `/api/chat/voice-proposal` |
| Product publication proposals | `PROPOSAL_ONLY` | `PENDING_APPROVAL` card requiring explicit user approval |
| Photograph analysis (Buyer Q&A) | `FULLY_CONNECTED` (Local Pillow + Core) | Pillow color/size extraction + DB matching -> Core Agent |
| Pricing calculations & safe seller bands | `FULLY_CONNECTED` | `compute_price_guidance` + `pricing_engine.py` |
| Buyer matching | `FULLY_CONNECTED` | `generate_and_persist_matches` via `/api/chat/tool-action` |
| Negotiation / Approval creation | `PROPOSAL_ONLY` | Stages proposals; human approves on `/approvals` |
| Order status, Escrow status, Seller earnings | `READ_ONLY_INTEGRATION` | Authorized SQLite aggregations (`query_escrow_snapshot`, `query_seller_earnings`) |
| Fabric fingerprint & verification explanation | `READ_ONLY_INTEGRATION` | `lookup_fabric_fingerprint` + `lookup_verification_record` |
| Escrow release / refund / dispute creation | `BLOCKED` (Intentional Security Guard) | Must use authenticated REST routes with idempotency & approvals |
