# WeaveID — Final College & Hackathon Demonstration Script

## 1. 2-Minute Project Overview (Elevator Pitch)
"India's handloom weavers create iconic regional textiles across every state, yet rural artisans lose margins to middlemen because of English-only interfaces, pricing opacity, and payment uncertainty on dispatch. Meanwhile, buyers struggle to trust remote shipments.

**WeaveID** solves this end-to-end as a voice-first, multilingual, agentic AI textile marketplace built with React, FastAPI, SQLite, Lyzr AI, LiveKit WebRTC, and Computer Vision:
- Artisans open a high-contrast maroon-and-ivory rural workspace (`/seller`), switch into any of **12 Indian languages**, speak to our **Lyzr Multilingual Voice & Core Agents** to price and list sarees in 13 simple guided steps, match directly with 30 buyers, and review plain-language **Human-in-the-Loop Approval Cards** before anything goes live.
- Every artisan order locks fair pricing constraints (`min price`, `max discount`), registers a close-up **SIFT + ORB + RANSAC + DINOv2** cloth fingerprint swatch before shipping, and protects money through a **simulated 3-milestone escrow ledger** (`30% Yarn`, `30% Weaving`, `40% Delivery`) backed by an append-only SHA-256 SQLite audit chain.
- Notice we stay strictly honest: financial transfers are simulated (`is_simulated=true`), and CV checks visual cloth similarity against the registered swatch without ever claiming to certify physical fibre composition or auto-releasing funds."

---

## 2. 5-Minute Live Demonstration Script (Recommended Main Flow)
1. **Launch & Landing (`0:00–0:45`):** Open http://127.0.0.1:8000/ (unified deployment). Switch the top language selector cleanly between English and Hindi (`हिन्दी`), showcasing the maroon-and-ivory heritage theme and Indian textile photography.
2. **Buyer Showcase & Main `₹35,000` Scenario (`0:45–2:00`):** Log in as **Demo Buyer** (`demo.buyer@weaveid.in` / `DemoBuyer!2026`). Watch the `2,000 ms` automated collection carousel -> visit `/buyer/catalogue` showing all **123 regional references** across 28 States & 8 UTs alongside `[Demo Sample]` artisan listings -> open `/buyer/orders` -> inspect **Order `WVID-68911569`** (`10` Sambalpuri sarees × `₹3,500` = `₹35,000`, `5%` fee = `₹1,750`, Artisan entitlement = `₹33,250`, Simulated Escrow `#2` `FUNDED`).
3. **Buyer AI + Photo Search (`2:00–2:30`):** Open `/buyer/assistant`, click **Check Payment & Milestone Status** (`POST /api/chat/voice-financial-query` reading real SQLite balances), and optionally upload a saree photo (`/api/chat/analyze-image`).
4. **Seller Rural Experience & Approvals (`2:30–3:45`):** Log out -> log in as **Demo Seller** (`demo.seller@weaveid.in` / `DemoSeller!2026`) -> automatically enters `/seller` with 6 oversized action cards. Show `/seller/approvals` (click **Explain in My Language** on the pending approval card), visit `/seller/escrow/2` to upload Milestone 1 yarn evidence (`₹9,975`), and preview `/seller/buyers` matching 31 buyers (`WB001`–`WB030` + Demo Buyer).
5. **Shared Fabric Verification Centre (`/verify`, `3:45–5:00`):** Show Cloth A vs Cloth A Duplicate (`POSSIBLE_REUSED_IMAGE`) vs Cloth B (`MISMATCH`), keep technical metrics collapsed by default, then click **Show Advanced Details** to reveal SIFT/ORB keypoints, RANSAC inliers, and DINOv2 cosine score—highlighting that payment releases ONLY on human buyer confirmation & approval.

---

## 3. 10-Minute Detailed Demonstration Script (Deep Technical Walkthrough)
1. **Minutes 0–1: Problem, Architecture & Unified Startup:** Explain `start_weaveid.bat` serving React production bundle + 89 FastAPI OpenAPI routes + 29 SQLite tables + 11,837 dataset records cleanly from port `8000`.
2. **Minutes 1–3: Rural Seller 13-Step Voice/Text Onboarding (`/seller/products/new`):** Walk through slots 1–13 (`₹2,200` cost, `₹3,500` ask, `₹3,000` min floor, `10%` max discount -> deterministic `₹3,150` minimum permitted unit price via `POST /api/pricing/calculate`), click **Explicit Artisan Approval: Publish Now**, and verify owner cost privacy from a Buyer view.
3. **Minutes 3–5: Buyer Discovery, Negotiation & Floor Enforcement:** Log in as Buyer, browse `123` catalogue images (`loading="lazy"`), submit an offer on Product 2, contrast a below-floor offer rejection vs valid offer -> Seller counteroffer -> Human Approval card -> Order Draft.
4. **Minutes 5–7: Milestone Escrow & Tamper-Evident Ledger (`/buyer/escrow/2` & `/seller/escrow/2`):** Walk sequential funding (`₹35,000`), Milestone 1 upload -> Buyer **Accept Evidence** / **Reject Evidence** -> **Approve & Release** (`₹9,975`), dispatch with locked `DEMO-SAMB-3`, and inspect append-only hash-chained `transaction_events`.
5. **Minutes 7–9: Live Physical Cloth A & Cloth B Verification (`/verify`):**
   - **Cloth A Setup:** Photograph physical swatch A (`Register Fabric Fingerprint`), then test: (1) shifted daylight photo (`MATCH`), (2) overlapping border crop (`MATCH` / `UNCERTAIN`), (3) exact duplicate file (`POSSIBLE_REUSED_IMAGE`), and (4) dark blurry photo (`INSUFFICIENT_IMAGE_QUALITY`).
   - **Cloth B Negative Test:** Upload physical Cloth B (`MISMATCH`) -> demonstrate **Raise Dispute & Freeze Escrow** freezing unreleased funds, optionally switching to **Demo Admin** (`demo.admin@weaveid.in`) to demonstrate admin dispute governance.
6. **Minutes 9–10: Live Multilingual Lyzr Voice Call (`Start Voice`) & Q&A:** Click **Start Voice**, speak in Hindi, demonstrate **Mute/Unmute**, **Interrupt**, **Speak Slower**, live timer (`05:00` cap), and **End Voice Call** cleanup.
