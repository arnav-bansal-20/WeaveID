# System & AI Agent Architecture

## 1. Project Overview
WeaveID is a voice-first, multilingual, agentic AI marketplace built for Indian rural weavers, handloom artisans, boutiques, retailers, and individual textile buyers. It separates the high-simplicity **Artisan Seller Workspace** (`/seller/*`) from the rich **Buyer Marketplace** (`/buyer/*`) while unifying both around a **Shared Fabric Verification Centre** (`/verify`), deterministic pricing/approval rules, and a simulated milestone escrow ledger.

## 2. Problem Statement
Rural Indian weavers face language barriers, middleman margin compression, opaque pricing, fake handloom claims, and payment insecurity on dispatch—whereas buyers hesitate to pre-pay remote sellers without delivery accountability.

## 3. Project Objectives
1. Enable conversational listing, pricing help, and status checks across **12 Indian languages** (`en`, `hi`, `kn`, `ta`, `te`, `ml`, `mr`, `bn`, `gu`, `pa`, `or`, `as`).
2. Keep every artisan constraint (`production_cost_paise`, `minimum_acceptable_price_paise`, `max_discount_pct`) deterministic and invisible to buyers.
3. Require explicit **Human-in-the-Loop Approval (`ApprovalRequest`)** before listings publish, negotiations settle, orders confirm, or escrow milestones release.
4. Provide local visual cloth comparison (`SIFT + ORB + RANSAC + DINOv2 + FAISS`) alongside honest non-overclaiming boundaries.
5. Protect simulated order payouts through sequential milestone holds and a tamper-evident hash-chained transaction ledger.

## 4. Proposed Solution & System Architecture

```mermaid
flowchart TB
  User["Artisan Seller / Buyer Browser (React 19 + Vite SPA)"] -->|"HTTP/HTTPS + JWT"| FastAPI["Unified FastAPI Application (:8000)"]
  User -->|"WebRTC Audio (livekit-client)"| LiveKit["Lyzr Voice LiveKit Cloud"]

  FastAPI --> Auth["JWT Auth & Role Guard"]
  FastAPI --> SPA["Production Static SPA (frontend/dist)"]
  FastAPI --> Assets["123 Catalogue .webp & Protected Swatch Routes"]
  FastAPI --> Biz["Matching, Negotiation, Pricing & Approval Engines"]
  FastAPI --> CV["Hybrid CV Engine (OpenCV SIFT/ORB/RANSAC + DINOv2 + FAISS)"]
  FastAPI --> Escrow["Simulated Escrow, Delivery & Dispute Service"]
  FastAPI --> DB["SQLite (backend/weaveid.db - 29 Tables, Triggers)"]

  FastAPI -->|"Server-side x-api-key"| LyzrCore["Lyzr Core Intelligence Agent (6b10f5b24ff17e921e241164)"]
  FastAPI -->|"Room Token Mint (/v1/sessions/start)"| LyzrVoice["Lyzr Voice API (6b10fdf36793953bba764c57)"]
  LyzrVoice --> LiveKit
```

## 5. Technology Stack
- **Frontend:** React `19.3.1`, TypeScript `~7.0.2`, Vite `^8.4.0`, Tailwind CSS `^4.3.5`, React Router `^7.18.7`, TanStack Query `^5.108.4`, Lucide React, Motion, lazy-loaded `livekit-client` (`^2.26.2`).
- **Backend:** Python `3.13`, FastAPI, SQLAlchemy ORM, Alembic (`d2c24bc2cbca`), Pydantic Settings, Passlib/PyJWT, HTTPX, Pillow.
- **Computer Vision & Retrieval:** OpenCV (`SIFT`, `ORB`, `RANSAC`), PyTorch + `transformers` (`facebook/dinov2-small` or compatible DINOv2), `faiss-cpu`, SHA-256 duplicate hashing.
- **AI Services:** Lyzr Studio Core Agent (`6b10f5b24ff17e921e241164`) & Lyzr Multilingual LiveKit Voice Agent (`6b10fdf36793953bba764c57`).

## 6. AI Agent Architecture

```mermaid
sequenceDiagram
  participant UI as React Frontend
  participant API as FastAPI AI/Voice Router
  participant DB as SQLite DB
  participant Core as Lyzr Core Agent
  participant Voice as Lyzr Voice + LiveKit

  UI->>API: POST /api/chat (message, language, product_id/order_id/escrow_id)
  API->>DB: Authorize user + sanitize context (strip owner cost floors for buyers)
  API->>Core: x-api-key + sanitized JSON snapshot + prompt
  Core-->>API: Natural language response in selected Indian script
  API->>DB: Persist ConversationSession & ConversationMessage
  API-->>UI: Return reply + latency

  UI->>API: POST /api/voice/start
  API->>Voice: Start room (agentId, userIdentity, roomName)
  Voice-->>API: livekitUrl + short-lived userToken
  API-->>UI: Ephemeral room credentials (never LYZR_API_KEY)
  UI->>Voice: LiveKit WebRTC Mic/Audio (auto-stop at 300s max)
  UI->>API: POST /api/voice/end (or keepalive on tab close)
  API->>Voice: Close room & mark SQLite session ended
```
