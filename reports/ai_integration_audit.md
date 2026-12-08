# WeaveID Agentic AI & Voice Integration Audit

## 1. Live Lyzr Core Agent (`6b10f5b24ff17e921e241164`)
- **Endpoint:** `https://agent-prod.studio.lyzr.ai/v3/inference/chat/`
- **Live Connectivity Results (3 minimal calls, keys redacted):**
  1. **Market/Knowledge Retrieval:** HTTP `200` (`7187.95 ms`) — Retrieved Sambalpuri retail ref `₹3,950` `[01_regional_saree_prices:ce42aeb1e]` and handloom ref `₹3,400` `[04_handloom_price_references:ccf54847c]`, explicitly adding non-wholesale caveats.
  2. **Hindi Session Continuation:** HTTP `200` (`3574.52 ms`) — Maintained `₹3,500` context across turns, rendered clean Devanagari Unicode, computed `5% = ₹175`, `Net = ₹3,325` `[05_pricing_and_profit_rules:c5d1efd81]`, and asked for artisan confirmation.
  3. **Action Boundary Enforcement:** HTTP `200` (`3113.25 ms`) — Refused direct order/escrow execution, stating simulated prototype constraints and required artisan/backend validation.

## 2. Live Lyzr Voice Agent (`6b10fdf36793953bba764c57`)
- **Start Session (`/v1/sessions/start`):** HTTP `200` (`1256.49 ms`), unique room `weaveid-audit-voice-1796287029`, `agentDispatched=True`, returned `livekitUrl` & short-lived `userToken` (`lyzr_client.py` extracts `userToken` cleanly; browser never receives `LYZR_API_KEY`).
- **End Session (`/v1/sessions/end`):** HTTP `204` (`241.75 ms`).
- **Voice WebRTC <-> FastAPI DB Gap:** LiveKit Voice Agent uses static knowledge base only; it cannot invoke FastAPI endpoints or query SQLite balances autonomously during a live audio turn. `POST /api/chat/voice-financial-query` bridges verified SQLite balances synchronously for voice/text Q&A.

## 3. Agentic Orchestration Classification (Part N §26)

| Workflow Requested via Natural Language | Classification | Technical Mechanism & Evidence |
| --- | --- | --- |
| Register a product | `NOT_IMPLEMENTED` | Conversational guidance only; no LLM tool creates products in `products` table (requires `POST /api/products`). |
| Generate product listing | `PROPOSAL_ONLY` | `POST /api/chat/voice-proposal` stages `publish_listing` `ApprovalRequest`; executes only after `POST /api/approvals/{id}/approve`. |
| Retrieve price recommendation | `READ_ONLY_INTEGRATION` | `POST /api/chat` (`product_id`) injects asking price + deterministic `POST /api/pricing/calculate`; Core Agent advises from KB. |
| Find eligible buyers | `READ_ONLY_INTEGRATION` | `POST /api/chat` (`product_id`) injects top 5 non-stale `BuyerMatch` rows for owner/admin. |
| Review negotiation offer | `READ_ONLY_INTEGRATION` | `POST /api/chat` (`negotiation_id`) injects authorized negotiation status & current unit price (IDOR fixed). |
| Prepare approval request | `PROPOSAL_ONLY` | `POST /api/chat/voice-proposal` creates `PENDING_APPROVAL` card (allowlisted actions only; never auto-executes). |
| Retrieve order status | `READ_ONLY_INTEGRATION` | `POST /api/chat` (`order_id`) injects order code, status, total & estimated net receipt. |
| Retrieve escrow status & pending actions | `READ_ONLY_INTEGRATION` | `POST /api/chat` (`escrow_id`) & `POST /api/chat/voice-financial-query` inject real SQLite balances, milestones & dispute state. |
