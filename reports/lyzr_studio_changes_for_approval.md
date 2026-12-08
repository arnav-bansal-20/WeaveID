# Recommended Lyzr Studio Configuration Changes (For User Approval)

> **Status:** Proposal only — no deployed Lyzr Studio agents were modified automatically.

## Current Verified Behavior
- **Core Intelligence Agent (`6b10f5b24ff17e921e241164`)**:
  - Works reliably over `POST https://agent-prod.studio.lyzr.ai/v3/inference/chat/`.
  - Receives role-aware, authorized SQLite context injected inside the `message` payload by `backend/app/services/ai_context_service.py` and answers product, region (`W003` -> Arunachal Pradesh), pricing, matching, and verification queries accurately.
- **Multilingual Voice Agent (`6b10fdf36793953bba764c57`)**:
  - Works reliably over `POST https://voice-livekit.studio.lyzr.ai/v1/sessions/{start,end}` (`{ agentId, userIdentity, roomName }`).
  - Lyzr's `/v1/sessions/start` endpoint does **not** accept custom system-prompt or per-request context JSON fields.
  - WeaveID client-side code (`AiAssistantWidget.tsx`) now transmits `[WeaveID Active Context] <voice_context_prompt>` via LiveKit `room.localParticipant.sendText(..., { topic: "lk.chat" })` / `publishData(..., { topic: "weaveid.context" })` upon room connection.

## Required Lyzr Studio Changes (Manual Approval Checklist)

To give spoken voice conversations the exact same product awareness and Buyer/Seller persona routing as text chat:

1. **Link Core Agent as a Managed Tool / Sub-Agent of Voice Agent (`6b10fdf36793953bba764c57`):**
   - Open Lyzr Studio -> **WeaveID - Multilingual Voice Assistant** (`6b10fdf36793953bba764c57`).
   - Under **Managed Agents / Sub-Agents**, add **WeaveID - Core Intelligence** (`6b10f5b24ff17e921e241164`) with delegation trigger:
     > *"Whenever the user asks about a specific garment/catalogue ID, price, stock, buyer match, order, escrow balance, or verification result, delegate to WeaveID - Core Intelligence with the exact `[WeaveID Active Context]` summary received in chat/data."*

2. **Enable Runtime `lk.chat` Text Stream Context Ingestion in Voice Prompt:**
   - Append to the Voice Agent's system instructions in Lyzr Studio:
     ```text
     If you receive a room text/chat message starting with "[WeaveID Active Context]", treat the Role, Page, Catalogue/Product ID, Region, Price, Stock, Order/Escrow, and Verification details inside it as the user's currently open screen.
     Switch persona automatically based on Role ("Role: buyer" -> helpful Indian handloom shopping & verification guide; "Role: artisan" -> simple, step-by-step seller assistant).
     Never invent live seller stock, order balances, or handloom origin certifications. For image analysis or escrow payouts, advise using the WeaveID screen buttons directly.
     ```

3. **Optional Knowledge Base Alignment:**
   - Ensure the Buyer FAQ / Shopping KB is attached alongside the Weaver / Pricing / Buyer Directory KBs already linked to Core Intelligence (`6b10f5b24ff17e921e241164`).
