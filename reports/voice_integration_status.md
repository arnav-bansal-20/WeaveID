# WeaveID Phase 6 — Voice & AI Integration Status

## 1. Architecture & Components Wired
- **Lyzr Core Intelligence Agent (`6b10f5b24ff17e921e241164`):** Wired to `POST /api/chat`, `POST /api/chat/analyze-image`, `POST /api/chat/voice-proposal`, and `POST /api/chat/voice-financial-query`.
- **Lyzr Multilingual Voice Agent (`6b10fdf36793953bba764c57`):** Wired via `POST /api/voice/start` and `POST /api/voice/end` using `livekit-client` (`Room`, `RoomEvent.TrackSubscribed`, `ActiveSpeakersChanged`, `TranscriptionReceived`) inside [AiAssistantWidget.tsx](file:///C:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/frontend/src/components/common/AiAssistantWidget.tsx).

## 2. Implemented Voice UI Controls & Safeguards
- **Lifecycle & Visual States:** Displays explicit voice states (`idle`, `connecting`, `listening`, `speaking`, `ended`), microphone status, mute/unmute toggle, playback volume slider, interrupt audio playback button, "Repeat" button, "Speak Slower" button (via Core Agent simple-language simplification), live transcription stream, and persisted session history browser.
- **Resource & Room Cleanup:** Closing/ending a call disconnects the LiveKit `Room` and invokes `POST /api/voice/end`. Unmount, `beforeunload`, JWT `401` expiry, and `Logout` (`registerVoiceCleanup` in `AuthContext.tsx`) all clean up active LiveKit sessions.
- **Voice Graceful Fallback:** If LiveKit room connection or microphone permission fails (such as inside headless CI or mic-less desktops), the widget logs a plain-language fallback notice and keeps text chat, escrow status lookup, and photo upload fully interactive.
- **Voice Financial & Image Grounding:**
  - `Ask Payment / Escrow Status` hits deterministic `POST /api/chat/voice-financial-query`, reading real SQLite balances rather than relying on static voice KB data.
  - Photo upload inside `AiAssistantWidget` routes through `POST /api/chat/analyze-image` (Pillow pixel stats + DB catalogue/product matching + Core Agent chat context) with an explicit disclaimer that the LiveKit audio agent does not see images.
- **Seller 13-Step Voice Product Entry (`SellerVoiceProductPage.tsx`):** Weavers step through 13 conversational slots using either live voice speech transcripts (`onVoiceTranscript`) or single-field keyboard entry, upload garment photos, save a backend draft (`POST /api/products`), and explicitly click **Explicit Artisan Approval: Publish Now** before publishing (`approval-gated`).

## 3. Known Limitations & Non-Destructive Proposal (Part G §18 & Architecture Gaps)
1. **Voice Agent Role Context Limitation:** `backend/app/services/lyzr_client.py` posts `{agentId, userIdentity, roomName}` to `https://voice-livekit.studio.lyzr.ai/v1/sessions/start`. Per-session system prompt overrides are not passed to the hosted Voice Agent payload, and `6b10fdf36793953bba764c57` carries artisan-focused system instructions.
   - **Frontend Mitigation:** When a logged-in `buyer` starts a voice call, `AiAssistantWidget.tsx` renders an explicit `voiceLimitNote` notice and provides role-aware Core Agent text chat (`POST /api/chat`), photo matching, and live SQLite escrow Q&A.
   - **Non-Destructive Recommendation:** Add a dedicated Buyer-persona Lyzr Voice Agent ID (or separate role instruction routing via `LYZR_BUYER_VOICE_AGENT_ID` in Lyzr Studio + `.env`) rather than overwriting the tested artisan prompt on `6b10fdf36793953bba764c57`.
2. **Audio Hardware in Headless CI:** Chromium Playwright verification validated Web UI rendering, text chat, `analyze-image`, and non-blocking voice UI controls; real microphone capture and LiveKit WebRTC bidirectional audio require manual human testing (logged in `manual_testing_checklist.md`).
