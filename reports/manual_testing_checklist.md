# WeaveID Manual Testing Checklist (Phase 5.5 + Phase 6)

Because headless automated tests cannot test physical microphone hardware, speaker playback, native human language comprehension across 12 regional tongues, or physical cloth re-photography under real lighting, complete these manual checks in Chrome or Edge:

## 1. Live Multilingual Voice Audio & Mic Test (Lyzr LiveKit + Puck)
- Open `http://127.0.0.1:5173`, log in as a **Seller** (e.g., `/register?role=artisan`), and open `/seller` or `/seller/assistant`.
- Click **Start Voice**, grant browser microphone permission, verify state transitions from `connecting` -> `listening` / `speaking`, and verify the unique room badge (`weaveid-voice-...`).
- Speak naturally in **Hindi**, **Odia**, **Kannada**, **Tamil**, or **English** asking about fair sari pricing or starting a product listing; verify audible Puck voice response and test **Mute/Unmute**, **Volume**, **Interrupt Audio**, **Speak Slower**, **Repeat**, and **End Voice Call** (`POST /api/voice/end` cleanup).
- Test **Buyer Voice Notice (`/buyer/assistant`)**: Click **Start Voice** as a Buyer and confirm the UI clearly warns that live voice audio defaults to artisan KB guidance while Buyer text chat / `Check Escrow Status` / photo upload use Buyer-aware endpoints.

## 2. Voice-First 13-Step Product Entry with Real Mic Speech (`/seller/products/new`)
- Start Voice inside the 13-step product registration screen and confirm spoken answers populate the active field via `onVoiceTranscript`, then save draft and test **Explicit Artisan Approval: Publish Now**.

## 3. Multilingual UI Verification Across All 12 Scripts
- Automated Playwright verified `English <-> Hindi (hi)`. Manually switch the `LanguageSwitcher` through **Kannada (`kn`), Tamil (`ta`), Telugu (`te`), Malayalam (`ml`), Marathi (`mr`), Bengali (`bn`), Gujarati (`gu`), Punjabi (`pa`), Odia (`or`), and Assamese (`as`)** to inspect native font legibility (`Noto Sans`), header wrapping on mobile width (`~393px`), and RTL/truncation hygiene.

## 4. Physical Textile Camera Re-Photography Test (Part I §15)
- On a smartphone or webcam at `/verify`, photograph a physical handwoven textile border/pallu swatch under natural daylight and register it via **Register Fabric Fingerprint** (`preserveOriginal: true` raw capture).
- Wait/re-frame from a realistic handheld angle and re-verify the same piece (`MATCH`) vs an alternate section/garment (`UNCERTAIN` or `MISMATCH`), plus confirm exact duplicate re-upload triggers `POSSIBLE_REUSED_IMAGE` and blurry dark photo triggers `INSUFFICIENT_IMAGE_QUALITY`.

## 5. Full Buyer -> Seller Dispute & Milestone Evidence UI Walkthrough
- Verify Buyer funding (`Simulate Fund`), Seller uploading milestone loom photo + tracking reference (`/seller/orders` & `/seller/escrow/:id`), Buyer reviewing/approving milestone release, and Buyer raising a dispute (`/buyer/disputes`) that freezes held escrow funds.
