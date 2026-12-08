# WeaveID — Project Limitations & Clear Scope Boundaries

1. **Simulated Financial Mode (`is_simulated=true`):**
   - Escrow funding, 3-milestone payouts (`30% / 30% / 40%`), platform commission (`5%`), dispute freezes, and admin refunds execute strictly inside SQLite ledger tables. **No real banking, UPI, or payment gateway settlement takes place.**
2. **Lyzr Voice Agent Buyer Role Context (`6b10fdf36793953bba764c57`):**
   - Because `/v1/sessions/start` takes `{agentId, userIdentity, roomName}` without per-call system prompt overrides, live LiveKit voice sessions continue using artisan-oriented system instructions even for Buyer callers, and cannot query SQLite mid-speech autonomously.
   - Mitigated cleanly in UI via a clear Buyer notice + Buyer-grounded Core Agent text chat (`POST /api/chat`), garment photo analysis (`POST /api/chat/analyze-image`), and deterministic SQLite balance queries (`POST /api/chat/voice-financial-query`). Configuring a second Buyer Voice Agent ID in Lyzr Studio + `.env` cleanly upgrades this without touching artisan behavior.
3. **Computer Vision Verification != Physical Manufacturing Certification:**
   - SIFT, ORB, RANSAC, and DINOv2 compare **visual consistency between two photographs** (`registered swatch` vs `delivered photo`). Visual matching **cannot certify handloom vs powerloom manufacture, geographic origin, or pure cotton/silk yarn content**, and **never** auto-releases final escrow money without explicit Buyer confirmation & approval.
   - Positive dataset benchmarks (`reports/fabric_verification_evaluation.md`) evaluated synthetic transformations; real smartphone camera re-photography under live room lighting requires human manual testing (`MANUAL_TEST_REQUIRED`).
4. **Internet Dependency for Conversational AI vs Local Offline Capabilities:**
   - Local catalogue browsing (123 images), product/order/escrow management, SQLite verification ledgers, and OpenCV/DINOv2 local CV checks run **100% locally without internet** (assuming cached weights), whereas **Lyzr Core Chat and LiveKit Voice require active internet connectivity and available Lyzr credits**.
5. **Local Network (Wi-Fi) Browser Camera & Microphone Constraints:**
   - Modern Chrome/Safari mobile browsers require a **secure context (`https://` or `localhost`)** to allow camera (`getUserMedia`) and LiveKit microphone capture. Accessing the server over plain `http://<LAN-IP>:8000` allows browsing/uploads from gallery, while live mic/camera capture requires HTTPS (see `reports/deployment_guide.md`).
6. **Manual Verification Checklist Items (`MANUAL_TEST_REQUIRED`):**
   - Real hardware microphone speech & speaker playback, 13-step live voice transcript fill, native visual inspection of 10 regional scripts beyond `en`/`hi`, and live physical cloth A & B camera captures remain human manual checks.
7. **Observed Minor `.env` Key Prefix Warning:**
   - Line 2 of local `.env` currently contains prefix `ddLYZR_CORE_AGENT_ID` (key name typo). `app.config` safely falls back to the verified Core Agent ID `"6b10f5b24ff17e921e241164"`, which `check_weaveid.bat` warns about cleanly without exposing any secret.
