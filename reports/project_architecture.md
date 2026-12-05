# WeaveID — Final Project Architecture Report

## 1. High-Level Unified Local Production Architecture

```mermaid
flowchart LR
  Browser["Desktop / Mobile Browser"] -->|"http://127.0.0.1:8000/"| UnifiedAPI["FastAPI Single Entry Point (app.main:app)"]
  Browser -->|"WebRTC Audio"| LiveKit["LiveKit Cloud Room"]

  subgraph UnifiedAPI["FastAPI Application (:8000)"]
    SPA["React 19 Production Bundle (frontend/dist/)"]
    Static["Catalogue .webp (/assets/clothing) & Product Photos"]
    Routers["89 OpenAPI Endpoints (Auth, Business, CV, Escrow, AI/Voice)"]
    Protected["Authorized Blob Endpoints (/api/fingerprints/{id}/image)"]
  end

  Routers --> SQLite["SQLite backend/weaveid.db (29 Tables + Ledger Triggers)"]
  Routers --> CVModels["OpenCV SIFT/ORB/RANSAC + DINOv2 + FAISS"]
  Routers -->|"Server-side x-api-key"| Lyzr["Lyzr Core (6b10f5b24ff17e921e241164) & Voice (6b10fdf36793953bba764c57)"]
  Lyzr --> LiveKit
```

## 2. Core Architectural Design Pillars
1. **Single-Origin Unified Production Serving (`backend/app/main.py`):** Serves compiled `frontend/dist` assets (`488.04 kB` core bundle + lazy-loaded `563.70 kB` `livekit-client` chunk), client-side React Router SPA refresh paths, `/assets/clothing/*.webp`, `/storage/product_images/*`, and `/api/*` API routes from one server on `:8000`.
2. **Role-Isolated Dual Portals:** Artisans (`/seller/*`) receive simplified large-touch navigation, 6 big action tiles, 13-step voice/text onboarding, and plain-language approvals; Buyers (`/buyer/*`) receive discovery carousels, filtering, cart/negotiations, and milestone/dispute protection.
3. **Deterministic Business Guardrails + LLM Co-Pilot:** Lyzr agents converse across 12 languages using sanitized DB context snapshots (`_build_sanitized_backend_context`), while pricing floors, inventory locks, approval state hashes, CV scoring, and escrow ledgers remain 100% deterministic in FastAPI + SQLite.
4. **Defense-in-Depth Storage & Privacy:** Private swatch and evidence folders (`/storage/fingerprints`, `/storage/escrow_evidence`) are unmounted statically and served strictly via participant authorization checks; owner cost/margin fields are stripped for buyer callers.

*(Full multi-diagram developer specs including ER schema, escrow state machine, and CV flowchart are in [docs/](file:///C:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/docs/README.md).)*
