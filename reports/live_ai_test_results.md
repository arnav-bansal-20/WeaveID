# WeaveID Phase 7 — Live Lyzr Core & Voice AI Integration Results

## 1. Existing Deployed Agents Used (No New AI Providers Introduced)
- **Core Intelligence Agent:** `6b10f5b24ff17e921e241164` (`https://agent-prod.studio.lyzr.ai/v3/inference/chat/`)
- **Multilingual Voice Agent:** `6b10fdf36793953bba764c57` (`https://voice-livekit.studio.lyzr.ai/v1/sessions/start` & `/v1/sessions/end`)

## 2. Minimal Live End-to-End Integration Probe Results (Executed Against Running `http://127.0.0.1:8000`)
To conserve Lyzr credits while proving real live connectivity on the seeded demonstration accounts (`demo.seller@weaveid.in` & `demo.buyer@weaveid.in`), 4 targeted requests were executed cleanly:

| Live Check | Endpoint | Actor | HTTP Status | Latency | Verified Real Result |
| --- | --- | --- | --- | --- | --- |
| Seller Hindi Core AI Consultation | `POST /api/chat` (`language="hi"`, `product_id=1`) | Demo Seller | `200` | `6257.8 ms` | Replied cleanly in Devanagari Hindi citing KB reference `₹3,950` for Sambalpuri Ikat saree (`[01_r...`) grounded with Product #1 context. |
| Buyer Real SQLite Escrow Q&A | `POST /api/chat/voice-financial-query` (`escrow_id=1`) | Demo Buyer | `200` | `7021.2 ms` | Returned `ai_used=true` and live SQLite values: `total_order_amount_inr=35000.0`, `commission_rate_pct=5.0`, `platform_commission_inr=1750.0`, `artisan_entitlement_inr=33250.0`, Milestone 1 `₹9,975.0 (AVAILABLE)`. |
| Buyer Garment Photo Inspection | `POST /api/chat/analyze-image` (`HandloomGCN/.../Image_1.jpg`) | Demo Buyer | `200` | `4952.3 ms` | Computed real Pillow stats (`500x500`, `avg_rgb=[134, 99, 73]`, `brightness_0_255=106.5`, `warm crimson / maroon / terracotta tones`), matched DB candidates, and stated LiveKit voice agent did not inspect pixels. |
| LiveKit Voice Room Start & End | `POST /api/voice/start` -> `POST /api/voice/end` | Demo Seller | `200` -> `200` | `1464.9 ms` (start) | Dispatched live room `weaveid-u1-1796292450-ef81eb` (`agent_dispatched=true`, ephemeral `userToken` returned cleanly; zero `LYZR_API_KEY` exposed) and closed cleanly via `/api/voice/end`. |
| Cross-Role Financial Isolation | `GET /api/artisans/me/earnings` | Demo Buyer | `403` | — | Buyer cleanly blocked from artisan earnings data. |

## 3. Honest Agent Configuration & Capability Findings
1. **Lyzr Voice Agent Role Awareness (`6b10fdf36793953bba764c57`):**
   - `backend/app/services/lyzr_client.py` calls `/v1/sessions/start` with `{agentId, userIdentity, roomName}`. Because per-session system prompt overrides are not passed in that payload, **the live Voice Agent continues to use its artisan-focused static knowledge base prompt even when a buyer connects via microphone**.
   - **Frontend Mitigation:** [AiAssistantWidget.tsx](file:///C:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/frontend/src/components/common/AiAssistantWidget.tsx) displays an explicit warning banner whenever a `buyer` starts live voice chat and provides role-aware text chat (`POST /api/chat`), garment photo matching (`POST /api/chat/analyze-image`), and deterministic SQLite financial status (`POST /api/chat/voice-financial-query`).
   - **Exact Configuration Change Required in Lyzr Studio (Separate Optional Upgrade):** Create a dedicated Buyer Voice Agent in Lyzr Studio with buyer shopping/verification system instructions, add `LYZR_BUYER_VOICE_AGENT_ID` to `.env`, and route buyer `/api/voice/start` sessions to it rather than overwriting the working artisan agent `6b10fdf36793953bba764c57`.
2. **Voice WebRTC <-> DB Autonomy:** LiveKit audio sessions cannot call FastAPI tools mid-utterance; live DB numbers are delivered via `/api/chat/voice-financial-query` and `/api/chat`.
3. **Photo Access Transparency:** Uploaded clothing images in `AiAssistantWidget` are inspected locally by Pillow + DB keyword lookup (`analyze-image`) and summarized to the Lyzr Core Agent (`POST /api/chat`), never falsely claiming live multimodal voice sight.
