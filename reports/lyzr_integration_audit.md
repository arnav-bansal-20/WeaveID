# WeaveID — Lyzr Integration Audit Report

## 1. Existing Lyzr Agent Inventory & Endpoint Verification

| Component | Agent Name | Agent ID | Endpoint(s) | Client Implementation |
| --- | --- | --- | --- | --- |
| Core Intelligence Agent | `WeaveID - Core Intelligence` | `6b10f5b24ff17e921e241164` | `POST https://agent-prod.studio.lyzr.ai/v3/inference/chat/` | `backend/app/services/lyzr_client.py` (`LyzrClient.send_chat`) |
| Multilingual Voice Agent | `WeaveID - Multilingual Voice Assistant` | `6b10fdf36793953bba764c57` | `POST https://voice-livekit.studio.lyzr.ai/v1/sessions/start`, `POST https://voice-livekit.studio.lyzr.ai/v1/sessions/end` | `backend/app/services/lyzr_client.py` (`start_voice_session`, `end_voice_session`) |

Reference CLI scripts audited:
- `test_lyzr_api.py` (sends `{ user_id, agent_id, session_id, message }` with `x-api-key`, 60s timeout).
- `test_voice_agent.py` (starts LiveKit room via `{ agentId, userIdentity, roomName }` and ends via `{ roomName }`, redacting URLs/tokens).

All API keys remain strictly server-side in `.env` (`Settings.lyzr_api_key`) and are never serialized to frontend responses, logs, or diagnostic views.

## 2. Root Causes Identified Before Fix

1. **Frontend Omitted Catalogue & Page Context (`BuyerCatalogueDetailPage.tsx`, `VerificationCentrePage.tsx`, etc.):**
   - Opening `/buyer/catalogue/W003` passed only an `initialPrompt` string to `<AiAssistantWidget />` and omitted `catalogueId` and `currentPage`.
   - When the user deleted the prompt and asked `"Which state makes this?"`, `/api/chat` received `product_id: null` and zero reference to `W003`, causing the Core Agent to report that no garment had been specified.
2. **Incomplete Context Schema (`backend/app/schemas/chat.py`, `backend/app/schemas/voice.py`):**
   - `ChatRequest` accepted only `product_id`, `negotiation_id`, `order_id`, and `escrow_id`, omitting `catalogue_id`, `fingerprint_id`, `verification_id`, and `current_page`.
   - `VoiceStartRequest` accepted only `language`.
3. **Lack of Structured Role Context & Live Tool Connectivity (`backend/app/routers/chat.py`):**
   - `CatalogueItem`, `FabricFingerprint`, `VerificationRecord`, buyer account/requirements/orders, and seller portfolio/earnings totals were not retrieved or passed into `/api/chat`.
   - Seller intents such as `"Find buyers for this product"` did not execute `generate_and_persist_matches`.
4. **Stale Chat Session Bleed Across Product Navigation (`AiAssistantWidget.tsx`):**
   - Switching from `W003` to `W001` preserved the previous `sessionId` and message transcript, risking pronoun contamination (`"this"`, `"it"`).
5. **Mismatched Quick Actions:**
   - `"Check Payment / Escrow Status"` was rendered whenever `user` was logged in, even on illustrative clothing showcase pages (`/buyer/catalogue/W003`) where no order or escrow exists.

## 3. Remediations Implemented

- Created `backend/app/services/ai_context_service.py` with role-aware, authorization-checked retrieval for `catalogue_id`, `product_id`, `negotiation_id`, `order_id`, `escrow_id`, `fingerprint_id`, `verification_id`, and `current_page`, wrapping free-text DB descriptions as untrusted factual snapshots.
- Strictly preserved cost/floor privacy (`production_cost_paise`, `minimum_acceptable_price_paise`, `max_discount_pct` omitted from LLM prompts; seller price bands calculated server-side).
- Updated `ChatRequest`, `ChatResponse`, `ChatToolActionRequest`, `VoiceStartRequest`, `VoiceStartResponse`, `/api/chat`, `/api/chat/tool-action`, `/api/chat/analyze-image`, `/api/chat/diagnostics`, and `/api/voice/start`.
- Updated `frontend/src/api/client.ts`, `frontend/src/components/common/AiAssistantWidget.tsx`, and all 7+ Buyer, Seller, Order, Escrow, and Verification pages mounting the widget, adding active context badges, automatic session reset on context switch, contextual quick actions, LiveKit text-stream context sync, and non-secret Developer Diagnostics.
