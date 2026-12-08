# WeaveID — Live Lyzr Integration & End-to-End Verification Results

## 1. Automated Regression Verification

1. **Backend Pytest Suite (`.\.venv\Scripts\python.exe -m pytest backend\tests -q`)**:
   - Result: **38 passed** in `59.59s` (0 failed, 0 skipped), using isolated SQLite databases and `MockLyzrClient` in `backend/tests/conftest.py`.
   - Includes `backend/tests/test_phase9_ai_context_and_tools.py` and `backend/tests/test_phase10_catalogue_and_sync.py` (verifies 123 DB catalogue entries, all 8 collections, HTTP `200` on all 123 `image_url` paths, W091–W099 Everyday Sarees separate from Signature Sarees, `everyday` & `regional` collection aliases, sorting, and Seller-to-Buyer create/publish/edit/unpublish lifecycle).
2. **Playwright E2E (`phase9_lyzr_context.spec.ts` + `phase10_marketplace_sync.spec.ts` against `http://127.0.0.1:8000`)**:
   - Result: **4 passed** in `1.0m` (`Desktop Chrome` & `Mobile Chrome` for both suites, 0 failed, 0 skipped).
   - Note: Browser `/api/chat` and `/api/chat/diagnostics` calls in Playwright were intercepted with mock JSON payloads to verify exact client request payloads without burning Lyzr credits during browser automation; live Lyzr Cloud calls were verified separately below.

## 2. Live Lyzr Core & Voice Verification Results (`http://127.0.0.1:8000`)

Executed live calls against the deployed Lyzr Core Agent (`6b10f5b24ff17e921e241164`) and Lyzr Voice Agent (`6b10fdf36793953bba764c57`).

| Test Case | Endpoint | HTTP Status | Latency / Tools | Observed Outcome |
| --- | --- | --- | --- | --- |
| `buyer_w003_which_state` | `POST /api/chat` | `200` (Lyzr `200`) | `5057 ms`, `lookup_catalogue_item` | Identified **Adi woven skirt and blouse** as traditionally associated with **Arunachal Pradesh**, noting illustrative catalogue reference status. |
| `buyer_w001_price` | `POST /api/chat` | `200` (Lyzr `200`) | `5785 ms`, `session_isolated_from_w003: true` | Reported **Uppada silk saree** indicative price **₹7,500 INR** (`₹4,500 – ₹12,500 INR`, `SIMULATED_DEMO_PRICE`) with `exact_artisan_listings_count: 0`. |
| `buyer_w003_can_i_buy` | `POST /api/chat` | `200` (Lyzr `200`) | `4499 ms` | Correctly answered **No, you cannot buy this item directly right now** (`0` matching artisan listings, reference range `₹2,400 – ₹6,400`). |
| `seller_earnings_query` | `POST /api/chat/tool-action` | `200` | `query_seller_earnings`, `ai_used: true` | Reported exact DB totals (**INR 0.00** released, **INR 0.00** held in escrow, simulated mode). |
| `seller_find_buyers` | `POST /api/chat/tool-action` | `200` | `lookup_product`, `generate_and_persist_matches`, `ai_used: true` | Executed matching engine live; found **1 fully eligible match** (`WB020`, Delhi Boutique, score `100/100`, simulated record) and sought human approval before outreach. |
| `buyer_photo_with_w003_context` | `POST /api/chat/analyze-image` | `200` | `context_fields: [buyer_account, catalogue_item, current_page]` | Extracted RGB `[114, 47, 55]` crimson/maroon telemetry, compared with `W003` (Arunachal Pradesh), and stated Voice Agent does not inspect pixels. |
| `voice_start_and_end_w003` | `POST /api/voice/start` + `/end` | `200` / `200` | Lyzr end status `204` | `agent_dispatched: true`, `livekit_url_present: true`, generated `voice_context_prompt` for `W003` (`Arunachal Pradesh`, INR `3900.0`). |
| `buyer_diagnostics_check` | `GET /api/chat/diagnostics` | `200` | `count: 5` | Returned correlation IDs, context fields, tools called, and status codes with zero API keys, JWTs, or PII. |
| `live_published_product_buyer_qa` | `POST /api/chat` | `200` | `fields: [buyer_account, current_page, product]` | Returned real published product price (**₹9,500.00**), decremented stock (**2 units**), and region (**Kanchipuram, Tamil Nadu**). |
| `live_order_escrow_qa` | `POST /api/chat` | `200` | `lookup_order`, `query_escrow_snapshot`, `query_buyer_account` | Reported live order status (`IN_PRODUCTION`), escrow status (`FUNDED`), and held simulated balance (**₹9,500.00**). |
| `live_verification_explanation` | `POST /api/chat/tool-action` | `200` | `verification_explain` | Explained real CV outcome (`POSSIBLE_REUSED_IMAGE` SHA-256 duplicate) with retake advice and no origin certification claim. |
| `live_seller_voice_start_end` | `POST /api/voice/start` + `/end` | `200` / `200` | Lyzr end status `204` | `agent_dispatched: true`, generated artisan voice prompt with product #17 & escrow earnings (`released INR 0.0, held INR 9500.0`). |

## 3. Manual Checks Required

- Live spoken microphone/speaker audio quality, regional-language pronunciation, interruption behavior, and physical fabric photography under real lighting require manual verification with physical devices.
