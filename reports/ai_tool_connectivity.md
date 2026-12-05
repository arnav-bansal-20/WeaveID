# WeaveID — AI Tool Connectivity & Safety Matrix

## 1. Implemented Backend Tools Invocable via AI Flows

| Tool / Engine | Endpoint(s) | Allowed Roles | Backing Service / Table | Human Approval / Guardrails |
| --- | --- | --- | --- | --- |
| `lookup_catalogue_item` | `/api/chat`, `/api/chat/tool-action` (`catalogue_similar`), `/api/chat/analyze-image`, `/api/voice/start` | All authenticated (`buyer`, `artisan`, `admin`) | `CatalogueItem` + matching published `Product` | Marks illustrative items `directly_purchasable_as_selected_item: false` unless exact published stock exists |
| `lookup_product` | `/api/chat`, `/api/chat/tool-action`, `/api/voice/start` | Owner artisan/admin for drafts; any for published | `Product`, `ProductInventory`, `ArtisanProfile` | Draft access returns HTTP 403 for non-owners; cost/floor secrets strictly omitted from LLM prompts |
| `generate_and_persist_matches` | `/api/chat`, `/api/chat/tool-action` (`find_buyers`) | `artisan` (product owner), `admin` | `app.services.matching_engine` (`BuyerMatch`, `BuyerRequirement`) | Simulated directory flagged `is_simulated: true`; no automated outreach without user approval |
| `compute_price_guidance` | `/api/chat`, `/api/chat/tool-action` (`suggest_price`) | `artisan` (product owner), `admin` | `compute_minimum_permitted_price_paise` + `CatalogueItem` | Server computes margin-protected INR range without ever leaking `production_cost_paise` or `minimum_acceptable_price_paise` into prompts |
| `query_seller_earnings` | `/api/chat`, `/api/chat/tool-action` (`seller_earnings`) | `artisan`, `admin` | `EscrowAccount`, `Order`, `Product`, `ApprovalRequest` | Read-only SQLite aggregation; explicitly labels balances simulated |
| `query_escrow_snapshot` | `/api/chat`, `/api/chat/voice-financial-query`, `/api/voice/start` | Order/Escrow buyer, owning artisan, `admin` | `EscrowAccount`, `EscrowMilestone`, `OrderDelivery`, `Dispute` | Read-only; unauthorized users get HTTP 403; AI cannot release/fund/refund escrow |
| `lookup_fabric_fingerprint` & `lookup_verification_record` | `/api/chat`, `/api/chat/tool-action` (`verification_explain`), `/api/voice/start` | Owning artisan, order buyer, submitter, published product viewer, `admin` | `FabricFingerprint`, `VerificationRecord` | States explicitly that CV verification assesses visual consistency only, not handloom/origin certification |
| `pillow_image_inspection` | `/api/chat/analyze-image` | All authenticated (`buyer`, `artisan`, `admin`) | Pillow image telemetry + DB match + active page context | Validates <= 5 MB image bytes; clarifies Voice Agent does not inspect uploaded images |
| `stage_voice_proposal_for_approval` | `/api/chat/voice-proposal` | `artisan` (product owner), `admin` | `ApprovalRequest` | Only creates `PENDING_APPROVAL` cards; never auto-executes publish, price update, or payment actions |

## 2. Developer Diagnostics Endpoint

- `GET /api/chat/diagnostics?limit=20` returns recent in-memory redacted traces scoped to `current_user.id` (or all for `admin`):
  - `correlation_id`, `timestamp`, `user_role`, `agent_id`, `channel`, `session_id`, `current_page`, `selected_product_id`, `selected_catalogue_id`, `selected_order_id`, `selected_escrow_id`, `selected_fingerprint_id`, `selected_verification_id`, `context_fields_included`, `backend_tools_called`, `lyzr_http_status`, `latency_ms`, `source_mode`.
- Zero API keys, JWTs, passwords, emails, or filesystem paths are stored or returned.
