# WeaveID — Technical Viva Questions & Crisp Evidence-Based Answers

1. **Q: Why did you build separate portals (`/seller` vs `/buyer`) instead of one standard e-commerce UI?**
   **A:** Rural handloom weavers often have limited English literacy and minimal technical familiarity, so `/seller` centers on a large microphone CTA, 6 big navigation cards, a 4-tab mobile bottom bar, plain-language `Approvals` cards, and a step-by-step single-question product onboarding wizard. Buyers get richer filtering across 123 catalogue styles, cart multi-checkout, and milestone/ledger inspection—both strictly gated by JWT role guards.

2. **Q: Why combine SIFT/ORB + RANSAC with DINOv2 instead of using deep learning alone?**
   **A:** In our 120-pair benchmark (`reports/fabric_verification_evaluation.md`), **DINOv2 alone yielded `3` false positives (`FAR = 0.05`)** when comparing two distinct garments from the same weaving tradition (because global semantic embeddings look visually similar). Adding **SIFT + ORB local keypoints with RANSAC homography geometric verification** reduced false accepts to **`0` (`FAR = 0.0000`, Precision `1.0000`)** while surviving brightness shifts, JPEG compression, `0.70x` scale, and overlapping crops.

3. **Q: Does a `MATCH` on `/verify` prove a saree is authentic GI-tagged handloom silk?**
   **A:** **No.** We explicitly disclose in the UI and architecture that CV verifies **visual consistency between two photographs** (the seller's pre-dispatch swatch vs the buyer's delivered photo). Physical fiber content and handloom manufacture require laboratory/loom audits, which is why CV **never auto-releases escrow funds** without explicit Buyer receipt confirmation and approval.

4. **Q: How do you prevent the AI LLM from hallucinating prices, leaking artisan floors, or approving payments autonomously?**
   **A:** Every sensitive constraint runs in deterministic Python services (`business_rules.py`, `approval_engine.py`, `escrow_service.py`):
   - Pricing floors (`max(min_acceptable, asking * (1 - max_discount/100))` -> `₹3,150` on our demo saree) live exclusively in SQLite and are stripped from buyer API responses and buyer AI contexts.
   - AI proposals (`POST /api/chat/voice-proposal`) can only stage `PENDING_APPROVAL` cards bound by SHA-256 `record_version_hash` and 24h `expires_at`—only an authenticated human user clicking `Approve` executes them.
   - `LYZR_API_KEY` stays strictly backend-side; browsers receive only short-lived LiveKit room tokens.

5. **Q: Why store all money in integer paise and use SQLite triggers on `transaction_events`?**
   **A:** Floating-point arithmetic causes rupee-rounding drift across milestone splits (`30% / 30% / 40%` of `₹33,250` -> `₹9,975 / ₹9,975 / ₹13,300` + `5%` fee `₹1,750` = `₹35,000`). Storing integer paise avoids rounding error, idempotency keys prevent double funding/releases, and SQLite `BEFORE UPDATE` / `BEFORE DELETE` triggers + SHA-256 hash chaining make the transaction ledger tamper-evident (`verify_ledger_integrity` + `reconcile_escrow_account`).

6. **Q: What happens if internet or Lyzr credits fail during the demonstration?**
   **A:** Because local assets (`123` catalogue images), SQLite data, CV fingerprinting (`OpenCV + local DINOv2 + FAISS`), negotiations, approvals, and simulated escrow run 100% locally, the marketplace continues operating cleanly, while `AiAssistantWidget` displays a clear connectivity fallback notice without crashing.

7. **Q: Why is the live Voice Agent notice shown to Buyers?**
   **A:** The deployed Lyzr LiveKit Voice Agent (`6b10fdf36793953bba764c57`) uses static artisan-oriented instructions over LiveKit `/v1/sessions/start`, so buyer callers see a transparent notice routing inventory, image inspection, and real DB escrow balance checks through buyer-aware Core Agent endpoints (`/api/chat`, `/api/chat/analyze-image`, `/api/chat/voice-financial-query`).
