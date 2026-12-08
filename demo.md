# WeaveID — Live Demonstration Guide

Use this step-by-step guide to demonstrate **WeaveID** end-to-end on **http://127.0.0.1:8000/**.

---

## 1. Start & Stop Commands

```bash
# Start unified server (FastAPI + compiled React UI on port 8000)
./start_weaveid.sh

# Verify readiness anytime
./check_weaveid.sh

# Stop server cleanly when finished
./stop_weaveid.sh
```

- **App URL**: http://127.0.0.1:8000/
- **API Health**: http://127.0.0.1:8000/health
- **Swagger API Docs**: http://127.0.0.1:8000/docs

---

## 2. Demo Credentials

| Role | Email | Password | What's Pre-Seeded |
| --- | --- | --- | --- |
| **Demo Seller** | `demo.seller@weaveid.in` | `DemoSeller!2026` | Sambalpuri Ikat products, 31 buyer matches, Order `WVID-C5CD6CAE`, Escrow `#1`, Fingerprint `#2` |
| **Demo Buyer** | `demo.buyer@weaveid.in` | `DemoBuyer!2026` | Full 123-item catalogue, 9 published seller products, Order `WVID-C5CD6CAE`, Escrow `#1` |
| **Demo Admin** | `demo.admin@weaveid.in` | `DemoAdmin!2026` | Dispute review & reconciliation demo |

Additional regional artisan sellers (all use password `DemoSeller!2026`):
- `lakshmi.kanchipuram@weaveid.in` (Tamil Nadu — Kanchipuram Korvai Silk Saree)
- `irfan.banaras@weaveid.in` (Uttar Pradesh — Banarasi Katan Silk Brocade Saree)
- `padma.pochampally@weaveid.in` (Telangana — Pochampally Double-Ikat Silk Saree)
- `harish.chanderi@weaveid.in` (Madhya Pradesh — Chanderi Silk-Cotton Kurta)
- `mira.assam@weaveid.in` (Assam — Sualkuchi Handloom Silk Mekhela Chador)
- `bhavna.jaipur@weaveid.in` (Rajasthan — Kota Doria Everyday Saree)

---

## 3. Recommended 5-Minute Walkthrough

### Step 1 — Landing Page & Buyer Marketplace (`/buyer`)
1. Open http://127.0.0.1:8000/ and log in as **Demo Buyer** (`demo.buyer@weaveid.in` / `DemoBuyer!2026`).
2. Highlight the **2-second automatic clothing slideshow** at the top and **Newly Listed Products** directly below (9 published regional artisan listings with real prices and stock).
3. Open **Reference Catalogue** (`/buyer/catalogue`) to show all **123 garments** across **8 collections** (including Everyday Sarees `W091`–`W099`) and category/region filters.

### Step 2 — Context-Aware Lyzr AI Assistant
1. Open catalogue item **`W003`** and ask the assistant:
   > *"Which state makes this?"*
   Expected answer: **Arunachal Pradesh**.
2. Switch to **`W001`** and ask the same question:
   > *"Which state makes this?"*
   Expected answer: **Andhra Pradesh** (proves live context switching per garment).

### Step 3 — Seller Workspace, Guardrails & Approvals (`/seller`)
1. Open an Incognito/second browser window and log in as **Demo Seller** (`demo.seller@weaveid.in` / `DemoSeller!2026`).
2. Show the rural-friendly Seller Workspace:
   - **Products & Pricing Floor**: Show production cost (₹2,200), asking price (₹3,500), minimum acceptable price (₹3,000), and max 10% discount guardrail (₹3,150 floor).
   - **Buyer Matches**: Show the **31 matched buyers** from the directory (`WB001`–`WB030` + Demo Buyer).
   - **Approval Gate**: Emphasize that no listing, price change, or buyer offer is binding without explicit weaver approval.

### Step 4 — Pre-Funded Simulated Milestone Escrow (`/buyer/orders` & `/seller/escrow`)
1. Open Order **`WVID-C5CD6CAE`** (Escrow `#1`, status `FUNDED`).
2. Walk through the **30–30–40 milestone flow**:
   - **Fund** → **Yarn Advance (30%)** → **50% Progress Photo** → **Delivery Fingerprint Gate** → **Final Release (40%)**.
3. Point out the **hash-chained append-only ledger** (`transaction_events`) and the **`is_simulated=true`** disclosure (no real bank transfers).

### Step 5 — Fabric Fingerprinting Verification (`/verify`)
1. Navigate to the **Shared Fabric Verification Centre** (`/verify`).
2. Select **Authorized Order `#1 (WVID-C5CD6CAE)`** and **Registered Fingerprint `FP #2 — DEMO-SAMB-2 (pallu_border)`**.
3. Upload a cloth swatch photo (for a matching test image, you can use `backend/storage/fingerprints/originals/fp_1_0d1f30993364.jpg` or any swatch from `datasets/`) and run verification.
4. Highlight the hybrid pipeline (**SHA-256 + OpenCV SIFT/ORB + RANSAC + local DINOv2 embeddings**) and the honest **`Needs Review`** fallback when lighting/wear reduces confidence.

### Step 6 — Multilingual Voice Agent (Optional Live Audio Demo)
1. In the assistant panel, switch language (e.g., **Hindi** or **Kannada**) and click **Start Voice Conversation** (requires microphone permission in browser).
2. Always click **End Voice Conversation** when finished to close the LiveKit session cleanly.

---

## 4. Resetting Demo Data (If Needed)

To reset only the demonstration records without touching the 123-item catalogue or directory buyers:

```bash
.venv/bin/python -m backend.scripts.seed_demo --reset-demo
```

If UI changes aren't appearing in the browser, do a hard refresh (**`Cmd + Shift + R`** on macOS / **`Ctrl + Shift + R`** on Windows).
