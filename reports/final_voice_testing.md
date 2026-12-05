# WeaveID — Final Voice & LiveKit Testing Report

## 1. Automated & Live API Verification (`PASS`)
- **Buyer Voice Session (`W003`, `language="hi"`):** `POST /api/voice/start` returned `200`, `agent_dispatched: true`, valid `livekit_url`, token, and `voice_context_prompt` (`Role: buyer. Page: buyer-catalogue-detail. Viewing catalogue reference W003... Arunachal Pradesh...`); `POST /api/voice/end` returned `200` with Lyzr status `204`.
- **Seller Voice Session (`Product #17`, `language="hi"`):** `POST /api/voice/start` returned `200`, `agent_dispatched: true`, and `voice_context_prompt` (`Role: artisan. Page: seller-buyers. Viewing product #17... INR 9500.0, available stock 2... released INR 0.0, held in escrow INR 9500.0.`); `POST /api/voice/end` returned `200` with Lyzr status `204`.
- **UI Controls Verified:** Start Voice, End Voice, Mute/Unmute, Volume slider, Interrupt button, 300s countdown timer, `beforeunload`/`pagehide` `keepalive` cleanup, `Active AI Context` badge, and LiveKit `sendText(..., { topic: "lk.chat" })` / `publishData` room context sync.

## 2. Manual Testing Boundaries (`MANUAL_TEST_REQUIRED`)
- **Spoken Microphone & Speaker Audio:** Headless CI cannot test physical microphone capture, speaker playback, barge-in timing, or audio quality.
- **Languages (`en`, `hi`, `kn`, `ta`, `te`):** UI switcher and Lyzr Core text replies verified; spoken pronunciation and ASR accuracy across all 5 languages remain `MANUAL_TEST_REQUIRED`.
- **Voice-to-Core Studio Delegation:** Lyzr `/v1/sessions/start` officially accepts `{ agentId, userIdentity, roomName }` only; exact Studio configuration instructions to link Voice (`6b10fdf36793953bba764c57`) to Core (`6b10f5b24ff17e921e241164`) and read `lk.chat` context packets are provided in `reports/lyzr_studio_changes_for_approval.md`.
