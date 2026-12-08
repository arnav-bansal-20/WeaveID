# WeaveID Phase 6 — Frontend Architecture Report

## 1. Tech Stack & Build Configuration
- **Framework & Language:** React `19.3.1` + TypeScript `~7.0.2` + Vite `^8.4.0` (`frontend/package.json`).
- **Styling & Design System:** Tailwind CSS `^4.3.5` (`@tailwindcss/vite`) styled with a warm Indian handloom palette (`frontend/src/index.css`):
  - Primary maroon / woven crimson: `#722F37`
  - Heritage ivory canvas: `#F7F3EA` / warm parchment cards `#FFFCF6` / divider tint `#EDE2D4`
  - Loom antique gold accent: `#B68B45`
  - Charcoal ink body text: `#26231F`
  - Heritage display serif (`Cormorant Garamond`) + multilingual readable UI sans (`Noto Sans` Indian script families) with `prefers-reduced-motion` safeguards.
- **Data Fetching & State:** `@tanstack/react-query` (`^5.108.4`), `react-router-dom` (`^7.18.7`), `lucide-react` (`^1.87.0`), `motion` (`^14.14.0`).
- **Realtime Voice WebRTC:** Official `livekit-client` (`^2.26.2`) connecting to ephemeral LiveKit rooms brokered server-side via `/api/voice/start` and `/api/voice/end`.
- **Vite Dev Proxy & Ports (`frontend/vite.config.ts`):** Defaults to port `5173` (`VITE_PORT` overridable for isolated test runs) and proxies `/api`, `/assets`, `/storage`, and `/health` to `VITE_API_TARGET` (`http://127.0.0.1:8000` by default). Production static bundle (`dist/`) compiled via `tsc -b && vite build`.

## 2. Source Tree Structure (`frontend/src/`)
- **Entry & Routing:** `main.tsx`, `App.tsx`, `index.css`, `App.css`
- **Typed Backend API Client:** `api/client.ts` (JWT persistence under `weaveid_jwt`, automatic `Authorization: Bearer` header injection, global `weaveid:unauthorized` 401 handler, structured FastAPI `detail.message` parsing, `fetchAuthorizedBlobUrl` for protected image assets)
- **Contexts:**
  - `contexts/AuthContext.tsx` — session bootstrap via `/api/auth/me`, role-based redirect helpers (`artisan`/`admin` -> `/seller`, `buyer` -> `/buyer`), automatic LiveKit room cleanup callback (`registerVoiceCleanup`) on logout or 401 expiry
  - `contexts/LanguageContext.tsx` — persisted UI & AI language state across 12 supported Indian languages (`en`, `hi`, `kn`, `ta`, `te`, `ml`, `mr`, `bn`, `gu`, `pa`, `or`, `as`)
  - `contexts/CartContext.tsx` — buyer inquiry/cart persistence with stock bounds
- **Translations (`i18n/translations.ts`):** 12-language UI dictionary and `formatINR` currency formatter (`paise -> ₹`).
- **Layouts:**
  - `layouts/BuyerLayout.tsx` — top marketplace header with compact language switcher, cart badge, and responsive buyer navigation
  - `layouts/SellerLayout.tsx` — high-contrast artisan workspace header + fixed 4-button mobile bottom navigation bar (`Home`, `Talk`, `Upload`, `Profile`)
- **Shared Components (`components/common/`):**
  - `ProtectedRoute.tsx` — enforces JWT auth and allowed roles (`buyer`, `artisan`, `admin`), redirecting mismatched roles to their native portal
  - `LanguageSwitcher.tsx` — 12-language selector (`max-w-[84px] sm:max-w-none` in compact header mode so 393px mobile viewports do not overflow)
  - `HeroSlideshow.tsx` — 2,000 ms automatic showcase carousel seeded from diverse live `/api/catalogue` collections with hover/focus pause, `prefers-reduced-motion` auto-pause, previous/next/dot buttons, touch swipe, and next-slide image preload
  - `ImageUploadControl.tsx` — accessible camera/gallery capture & drag-and-drop uploader; supports optional client compression for product thumbnails while explicitly preserving unmodified raw files (`preserveOriginal: true`) for CV fabric fingerprinting
  - `AiAssistantWidget.tsx` — unified Lyzr Voice (LiveKit WebRTC audio) + Core Agent chat + garment photo inspection (`POST /api/chat/analyze-image`) + deterministic DB financial status lookup (`POST /api/chat/voice-financial-query`) + mute/unmute, volume slider, interrupt playback, repeat, speak-slower, and persisted conversation history
  - `EscrowTimeline.tsx` — shared dynamic milestone stepper rendered directly from backend `EscrowAccount.milestones`, handling simulated funding, milestone evidence upload, submission, buyer review/approval, milestone release, and dispute filing
- **Pages (`pages/`):**
  - `common/LandingPage.tsx` (`/`), `common/AuthPages.tsx` (`/login`, `/register`), `common/VerificationCentrePage.tsx` (`/verify`, `/verify/history`)
  - `buyer/`: `BuyerHomePage.tsx`, `BuyerCataloguePage.tsx`, `BuyerProductDetailPage.tsx`, `BuyerMarketplacePages.tsx`
  - `seller/`: `SellerHomePage.tsx`, `SellerVoiceProductPage.tsx`, `SellerWorkspacePages.tsx`

## 3. Portal Separation & Security Architecture
- **Role-Based Route Isolation:** Sellers registering or logging in (`role="artisan"`) land on `/seller`; visiting `/buyer/*` redirects cleanly back to `/seller`. Buyers (`role="buyer"`) land on `/buyer`; visiting `/seller/*` redirects cleanly back to `/buyer`.
- **Owner-Private Data Protection:** Product floor margins (`production_cost_paise`, `minimum_acceptable_price_paise`, `max_discount_pct`, `minimum_permitted_price_paise`, `reserved_stock`) are stripped server-side for buyer/public callers and never rendered in buyer components.
- **No Exposed API Keys:** `LYZR_API_KEY` remains strictly in backend `.env`; the browser receives only short-lived LiveKit room tokens via authenticated `POST /api/voice/start` calls.
