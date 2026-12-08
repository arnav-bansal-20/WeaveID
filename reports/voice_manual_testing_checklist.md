# WeaveID Phase 7 — Manual Voice, Audio & Physical Textile Verification Checklist

Automated backend suites and headless Playwright browser tests **cannot** test real human speech comprehension across 12 regional accents, physical laptop/phone microphone acoustics, speaker audio playback, or physical textile re-photography under indoor lighting. Execute these manual checks in Chrome or Edge before live presentation:

## 1. Live Multilingual Voice Audio & Mic Controls (`MANUAL_TEST_REQUIRED`)
1. Launch the full stack with `start_weaveid.bat` and open http://127.0.0.1:5173/ in Chrome or Edge.
2. Log in as the **Demo Seller** (`demo.seller@weaveid.in` / `DemoSeller!2026`) -> opens `/seller`.
3. Click **Start Voice** in the AI Voice Assistant card and **Allow** browser microphone access.
4. Confirm status transitions cleanly from `connecting` -> `listening` / `speaking` and inspect the connected LiveKit room code badge.
5. Speak in **Hindi** (or Odia/Kannada/Tamil/English), e.g., *"Meri Sambalpuri saree ki sahi keemat kya honi chahiye?"*:
   - Confirm audible Puck AI voice response over speakers/headphones.
   - Verify live transcription lines appear cleanly inside the transcript box.
   - Test **Mute / Unmute**, **Volume slider**, **Interrupt Audio**, **Repeat**, and **Speak Slower**.
   - Click **End Voice Call** and verify clean session teardown (no ongoing mic indicator in browser tab).
6. Test **Conversation Isolation & Logout Cleanup:** Start a voice call, click **Logout** cleanly while connected, and verify the browser mic indicator disappears and `/api/voice/end` terminates the room.
7. Test **Buyer Voice Notice (`/buyer/assistant`):** Log in as **Demo Buyer** (`demo.buyer@weaveid.in` / `DemoBuyer!2026`), click **Start Voice**, and confirm the yellow Buyer-mode notice explains that voice audio uses shared artisan KB prompts while text chat / photo upload / `Check Payment / Escrow Status` use live buyer-aware endpoints.

## 2. Voice-First 13-Step Product Entry with Real Mic Speech (`MANUAL_TEST_REQUIRED`)
- On `/seller/products/new`, start Voice and speak answers cleanly for several slots to confirm spoken transcription populates the active input (`onVoiceTranscript`) without overwriting manual edits.

## 3. Multilingual UI Script Review Across All 12 Languages (`MANUAL_TEST_REQUIRED`)
- Automated tests verified `English <-> Hindi (hi)`. Manually toggle the `LanguageSwitcher` across **Kannada, Tamil, Telugu, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Odia, and Assamese** on desktop and mobile widths to confirm native font legibility and button fit.

## 4. Physical Textile Camera Re-Photography (`MANUAL_TEST_REQUIRED`)
- On `/verify` (or smartphone camera), photograph a real physical handwoven cloth border/pallu in daylight (`Register Fabric Fingerprint`), then retake a fresh shifted photo of the same swatch (`Verify Fabric Photo`) to inspect real-world `MATCH` vs `UNCERTAIN` vs `MISMATCH` behavior.
