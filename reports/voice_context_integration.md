# WeaveID — Multilingual Voice Context Integration Report

## 1. Audited Lyzr Voice API Contract

From `test_voice_agent.py` and `backend/app/services/lyzr_client.py`:
- `POST https://voice-livekit.studio.lyzr.ai/v1/sessions/start` accepts strictly:
  - `{ "agentId": "6b10fdf36793953bba764c57", "userIdentity": "<weaveid_voice_user_...>", "roomName": "<unique_room>" }`
  - Undocumented system prompt or custom context fields are **not** invented or forced onto the `/v1/sessions/start` request body.
- `POST https://voice-livekit.studio.lyzr.ai/v1/sessions/end` accepts `{ "roomName": "<unique_room>" }`.

## 2. How Voice Context Sync Works in WeaveID

1. **Backend Context Assembly on `/api/voice/start`:**
   - `VoiceStartRequest` now accepts `language`, `current_page`, `catalogue_id`, `product_id`, `negotiation_id`, `order_id`, `escrow_id`, `fingerprint_id`, and `verification_id`.
   - `backend/app/routers/voice.py` runs `build_structured_backend_context(...)` with full authorization checks, records telemetry in diagnostics (`channel="voice_start"`), and returns `context_label`, `context_fields`, `voice_context_prompt`, and `context_sync_supported=true` inside `VoiceStartResponse`.
2. **Client-Side LiveKit Room Context Sync (`AiAssistantWidget.tsx`):**
   - Upon `room.connect(livekit_url, token)`, the widget displays the active `voice_context_prompt` banner (`Synced context (...)`) and attempts to transmit `[WeaveID Active Context] <summary>` into the LiveKit room via `room.localParticipant.sendText(..., { topic: "lk.chat" })` (falling back to `publishData(..., { topic: "weaveid.context" })` if `sendText` is absent), wrapped cleanly in non-fatal `try/catch`.
3. **Backend Bridge for Voice Financial & Tool Queries:**
   - Because the deployed LiveKit Voice Agent primarily uses its Lyzr Studio knowledge base and cannot directly query WeaveID SQLite tables or inspect uploaded pixels:
     - Database financial queries (`"How much money have I received?"`, `"What is held in escrow?"`) and marketplace tool actions (`find_buyers`, `suggest_price`, `inventory_check`, `verification_explain`) are routed through `/api/chat/voice-financial-query` and `/api/chat/tool-action`.
     - Uploaded garment photographs are analyzed by FastAPI + Pillow telemetry and explained via `/api/chat/analyze-image` (Core Agent), with `vision_note` explicitly disclosing that Voice Agent does not directly see uploaded photos.

## 3. Manual vs. Automated Verification Boundary

- Automated API tests verified live `/api/voice/start` dispatch (`agent_dispatched: true`, valid `livekit_url` and short-lived token, `voice_context_prompt` populated for `W003`) and clean `/api/voice/end` cleanup (`lyzr_status_code: 204`).
- Full spoken bidirectional WebRTC microphone audio and whether the deployed Lyzr Studio Voice workflow reads `lk.chat` runtime text packets or uses Core Agent delegation during live speech require live browser microphone interaction in a user session or inspection inside Lyzr Studio.
