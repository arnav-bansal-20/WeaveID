# WeaveID — Final Manual Testing Checklist (Hardware, Live Audio & Physical Cloth)

Automated CI covered software, REST APIs, DB integrity, CV algorithms on sample imagery, browser responsiveness, and live Lyzr Core/Voice API handshakes. Complete these manual steps before your final live jury/viva:

## A. Live Microphone, Speaker & Multilingual Voice Test (`http://127.0.0.1:8000`)
- [ ] **English / Hindi / Kannada / Tamil / Telugu:** Switch language in top bar -> click **Start Voice** -> grant Chrome mic permission -> speak a question -> confirm audible AI voice response and live transcript box updates.
- [ ] **Controls:** Test **Mute / Unmute**, **Volume** slider, **Interrupt** button, **Speak Slower**, **Repeat Last**, and **End Voice** (verify green indicator stops and credit timer clears).
- [ ] **Lyzr Studio Delegation Check:** After applying `reports/lyzr_studio_changes_for_approval.md` in Lyzr Studio, open `/buyer/catalogue/W003`, click **Start Voice**, and ask verbally *"Which state makes this?"* to confirm LiveKit `lk.chat` context handoff works in live speech.

## B. Physical Fabric Fingerprinting Check (`/verify`)
- [ ] Prepare two real cloth swatches (e.g., Saree A pallu border and a different cloth B) under bright natural daylight.
- [ ] Log in as Seller (`demo.seller@weaveid.in`) -> `/verify` -> register a crisp close-up of Cloth A.
- [ ] Log in as Buyer (`demo.buyer@weaveid.in`) -> test:
  1. Re-uploading the exact same image file -> confirm `POSSIBLE_REUSED_IMAGE`.
  2. Uploading a freshly photographed blurry/dark photo -> confirm `INSUFFICIENT_IMAGE_QUALITY`.
  3. Uploading a fresh crisp photo of Cloth A -> inspect `MATCH` / `UNCERTAIN` & toggle `Show Advanced Details` to inspect SIFT/ORB/RANSAC/DINOv2 visualization.
  4. Uploading a crisp photo of Cloth B -> confirm `MISMATCH` and test **Raise Dispute & Freeze Escrow**.
