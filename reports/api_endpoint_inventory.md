# WeaveID Complete API Endpoint Inventory

- **Source:** Live OpenAPI schema extracted from `http://127.0.0.1:8000/openapi.json`
- **Total OpenAPI Paths:** `86`
- **Total Registered HTTP Operations:** `98`

| Method | Path | Auth | Request Schema | Response Schema | Tags |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/approvals` | Bearer JWT | `-` | `array` | approvals |
| `GET` | `/api/approvals/{approval_id}` | Bearer JWT | `-` | `ApprovalCardResponse` | approvals |
| `POST` | `/api/approvals/{approval_id}/approve` | Bearer JWT | `ApprovalDecisionInput` | `ApprovalCardResponse` | approvals |
| `POST` | `/api/approvals/{approval_id}/cancel` | Bearer JWT | `ApprovalDecisionInput` | `ApprovalCardResponse` | approvals |
| `POST` | `/api/approvals/{approval_id}/reject` | Bearer JWT | `ApprovalDecisionInput` | `ApprovalCardResponse` | approvals |
| `POST` | `/api/approvals/{approval_id}/request-changes` | Bearer JWT | `ApprovalDecisionInput` | `ApprovalCardResponse` | approvals |
| `GET` | `/api/artisans/me` | Bearer JWT | `-` | `ArtisanProfileResponse` | artisans |
| `PATCH` | `/api/artisans/me` | Bearer JWT | `ArtisanProfileUpdateRequest` | `ArtisanProfileResponse` | artisans |
| `GET` | `/api/artisans/me/earnings` | Bearer JWT | `-` | `ArtisanEarningsResponse` | escrow |
| `POST` | `/api/auth/login` | Public | `UserLoginRequest` | `TokenResponse` | authentication |
| `GET` | `/api/auth/me` | Bearer JWT | `-` | `UserSummary` | authentication |
| `POST` | `/api/auth/register` | Public | `UserRegisterRequest` | `TokenResponse` | authentication |
| `GET` | `/api/buyers/me` | Bearer JWT | `-` | `BuyerPrivateProfileResponse` | buyers |
| `PATCH` | `/api/buyers/me` | Bearer JWT | `BuyerProfileUpdateRequest` | `BuyerPrivateProfileResponse` | buyers |
| `GET` | `/api/buyers/me/transactions` | Bearer JWT | `-` | `BuyerTransactionsResponse` | escrow |
| `GET` | `/api/buyers/requirements` | Bearer JWT | `-` | `array` | buyers |
| `POST` | `/api/buyers/requirements` | Bearer JWT | `BuyerRequirementCreateRequest` | `BuyerRequirementResponse` | buyers |
| `DELETE` | `/api/buyers/requirements/{req_id}` | Bearer JWT | `-` | `object` | buyers |
| `PATCH` | `/api/buyers/requirements/{req_id}` | Bearer JWT | `BuyerRequirementUpdateRequest` | `BuyerRequirementResponse` | buyers |
| `GET` | `/api/buyers/simulated` | Bearer JWT | `-` | `array` | buyers |
| `GET` | `/api/catalogue` | Public | `-` | `CatalogueListResponse` | catalogue |
| `GET` | `/api/catalogue/categories` | Public | `-` | `CatalogueFacetsResponse` | catalogue |
| `GET` | `/api/catalogue/collections` | Public | `-` | `CatalogueFacetsResponse` | catalogue |
| `GET` | `/api/catalogue/regions` | Public | `-` | `CatalogueFacetsResponse` | catalogue |
| `GET` | `/api/catalogue/{catalogue_id}` | Public | `-` | `CatalogueItemResponse` | catalogue |
| `POST` | `/api/chat` | Bearer JWT | `ChatRequest` | `ChatResponse` | ai-chat |
| `GET` | `/api/chat/sessions` | Bearer JWT | `-` | `array` | ai-chat |
| `GET` | `/api/chat/sessions/{session_id}/messages` | Bearer JWT | `-` | `array` | ai-chat |
| `POST` | `/api/chat/voice-financial-query` | Bearer JWT | `VoiceFinancialQueryRequest` | `VoiceFinancialQueryResponse` | ai-chat |
| `POST` | `/api/chat/voice-proposal` | Bearer JWT | `VoiceProposalRequest` | `ApprovalCardResponse` | ai-chat |
| `GET` | `/api/disputes` | Bearer JWT | `-` | `array` | disputes |
| `GET` | `/api/disputes/{dispute_id}` | Bearer JWT | `-` | `DisputeResponse` | disputes |
| `POST` | `/api/disputes/{dispute_id}/evidence` | Bearer JWT | `Body_add_dispute_evidence_api_disputes__dispute_id__evidence_post` | `DisputeEvidenceResponse` | disputes |
| `POST` | `/api/disputes/{dispute_id}/resolve` | Bearer JWT | `DisputeResolveRequest` | `DisputeResponse` | disputes |
| `GET` | `/api/escrow` | Bearer JWT | `-` | `array` | escrow |
| `GET` | `/api/escrow/{escrow_id}` | Bearer JWT | `-` | `EscrowAccountResponse` | escrow |
| `POST` | `/api/escrow/{escrow_id}/fund` | Bearer JWT | `EscrowFundRequest` | `EscrowAccountResponse` | escrow |
| `GET` | `/api/escrow/{escrow_id}/integrity` | Bearer JWT | `-` | `LedgerIntegrityResponse` | escrow |
| `GET` | `/api/escrow/{escrow_id}/ledger` | Bearer JWT | `-` | `array` | escrow |
| `GET` | `/api/escrow/{escrow_id}/milestones` | Bearer JWT | `-` | `array` | escrow |
| `GET` | `/api/escrow/{escrow_id}/milestones/{milestone_id}/evidence` | Bearer JWT | `-` | `array` | escrow |
| `POST` | `/api/escrow/{escrow_id}/milestones/{milestone_id}/evidence` | Bearer JWT | `Body_upload_milestone_evidence_api_escrow__escrow_id__milestones__milestone_id__evidence_post` | `MilestoneEvidenceResponse` | escrow |
| `POST` | `/api/escrow/{escrow_id}/milestones/{milestone_id}/release` | Bearer JWT | `MilestoneReleaseRequest` | `EscrowAccountResponse` | escrow |
| `POST` | `/api/escrow/{escrow_id}/milestones/{milestone_id}/request-approval` | Bearer JWT | `json` | `ApprovalCardResponse` | escrow |
| `POST` | `/api/escrow/{escrow_id}/milestones/{milestone_id}/review` | Bearer JWT | `MilestoneReviewRequest` | `EscrowMilestoneResponse` | escrow |
| `POST` | `/api/escrow/{escrow_id}/milestones/{milestone_id}/submit` | Bearer JWT | `json` | `EscrowMilestoneResponse` | escrow |
| `GET` | `/api/escrow/{escrow_id}/reconciliation` | Bearer JWT | `-` | `ReconciliationResponse` | escrow |
| `POST` | `/api/escrow/{escrow_id}/refund` | Bearer JWT | `EscrowRefundRequest` | `EscrowAccountResponse` | escrow |
| `GET` | `/api/escrow/{escrow_id}/summary` | Bearer JWT | `-` | `EscrowSummaryResponse` | escrow |
| `GET` | `/api/fingerprints` | Bearer JWT | `-` | `array` | fabric-fingerprinting |
| `POST` | `/api/fingerprints/register` | Bearer JWT | `Body_register_fabric_fingerprint_api_fingerprints_register_post` | `FingerprintRegisterResponse` | fabric-fingerprinting |
| `POST` | `/api/fingerprints/search` | Bearer JWT | `Body_search_similar_fabrics_api_fingerprints_search_post` | `FingerprintSearchResponse` | fabric-fingerprinting |
| `GET` | `/api/fingerprints/{fingerprint_id}` | Bearer JWT | `-` | `FingerprintSummaryResponse` | fabric-fingerprinting |
| `GET` | `/api/fingerprints/{fingerprint_id}/history` | Bearer JWT | `-` | `array` | fabric-fingerprinting |
| `POST` | `/api/fingerprints/{fingerprint_id}/verify` | Bearer JWT | `Body_verify_fabric_fingerprint_api_fingerprints__fingerprint_id__verify_post` | `VerificationResponse` | fabric-fingerprinting |
| `GET` | `/api/matches/{match_id}` | Bearer JWT | `-` | `MatchResponse` | buyer-matching |
| `GET` | `/api/negotiations` | Bearer JWT | `-` | `array` | negotiations |
| `POST` | `/api/negotiations` | Bearer JWT | `NegotiationCreateRequest` | `NegotiationResponse` | negotiations |
| `GET` | `/api/negotiations/{negotiation_id}` | Bearer JWT | `-` | `NegotiationResponse` | negotiations |
| `POST` | `/api/negotiations/{negotiation_id}/counteroffer` | Bearer JWT | `NegotiationOfferRequest` | `NegotiationOfferResponse` | negotiations |
| `GET` | `/api/negotiations/{negotiation_id}/history` | Bearer JWT | `-` | `array` | negotiations |
| `POST` | `/api/negotiations/{negotiation_id}/offers` | Bearer JWT | `NegotiationOfferRequest` | `NegotiationOfferResponse` | negotiations |
| `POST` | `/api/negotiations/{negotiation_id}/reject` | Bearer JWT | `NegotiationActionNote` | `NegotiationResponse` | negotiations |
| `POST` | `/api/negotiations/{negotiation_id}/request-acceptance` | Bearer JWT | `NegotiationActionNote` | `ApprovalCardResponse` | negotiations |
| `GET` | `/api/notifications` | Bearer JWT | `-` | `array` | notifications |
| `POST` | `/api/notifications/{notification_id}/read` | Bearer JWT | `-` | `NotificationResponse` | notifications |
| `GET` | `/api/orders` | Bearer JWT | `-` | `array` | orders |
| `POST` | `/api/orders` | Bearer JWT | `OrderCreateRequest` | `OrderResponse` | orders |
| `GET` | `/api/orders/{order_id}` | Bearer JWT | `-` | `OrderResponse` | orders |
| `POST` | `/api/orders/{order_id}/accept` | Bearer JWT | `-` | `OrderResponse` | orders |
| `POST` | `/api/orders/{order_id}/accept-simulated` | Bearer JWT | `OrderAcceptSimulatedRequest` | `OrderResponse` | orders |
| `POST` | `/api/orders/{order_id}/cancel` | Bearer JWT | `OrderCancelRequest` | `OrderResponse` | orders |
| `GET` | `/api/orders/{order_id}/delivery` | Bearer JWT | `-` | `OrderDeliveryResponse` | delivery |
| `POST` | `/api/orders/{order_id}/delivery/accept` | Bearer JWT | `json` | `OrderDeliveryResponse` | delivery |
| `POST` | `/api/orders/{order_id}/delivery/confirm-receipt` | Bearer JWT | `-` | `OrderDeliveryResponse` | delivery |
| `POST` | `/api/orders/{order_id}/delivery/verify` | Bearer JWT | `Body_verify_order_delivery_fabric_api_orders__order_id__delivery_verify_post` | `DeliveryVerificationResponse` | delivery |
| `POST` | `/api/orders/{order_id}/dispatch` | Bearer JWT | `DispatchOrderRequest` | `OrderDeliveryResponse` | delivery |
| `POST` | `/api/orders/{order_id}/disputes` | Bearer JWT | `DisputeCreateRequest` | `DisputeResponse` | disputes |
| `GET` | `/api/orders/{order_id}/escrow` | Bearer JWT | `-` | `EscrowAccountResponse` | escrow |
| `POST` | `/api/orders/{order_id}/escrow` | Bearer JWT | `json` | `EscrowAccountResponse` | escrow |
| `GET` | `/api/orders/{order_id}/history` | Bearer JWT | `-` | `array` | orders |
| `POST` | `/api/orders/{order_id}/request-confirmation` | Bearer JWT | `-` | `ApprovalCardResponse` | orders |
| `GET` | `/api/outreach` | Bearer JWT | `-` | `array` | simulated-outreach |
| `POST` | `/api/outreach/drafts` | Bearer JWT | `OutreachDraftCreateRequest` | `SimulatedOutreachResponse` | simulated-outreach |
| `GET` | `/api/outreach/{outreach_id}` | Bearer JWT | `-` | `SimulatedOutreachResponse` | simulated-outreach |
| `POST` | `/api/pricing/calculate` | Bearer JWT | `PricingCalculateRequest` | `json` | pricing |
| `POST` | `/api/pricing/validate-offer` | Bearer JWT | `OfferValidateRequest` | `json` | pricing |
| `GET` | `/api/products` | Bearer JWT | `-` | `json` | products |
| `POST` | `/api/products` | Bearer JWT | `ProductCreateRequest` | `ProductOwnerResponse` | products |
| `DELETE` | `/api/products/{product_id}` | Bearer JWT | `-` | `object` | products |
| `GET` | `/api/products/{product_id}` | Bearer JWT | `-` | `json` | products |
| `PATCH` | `/api/products/{product_id}` | Bearer JWT | `ProductUpdateRequest` | `ProductOwnerResponse` | products |
| `POST` | `/api/products/{product_id}/images` | Bearer JWT | `Body_upload_product_image_api_products__product_id__images_post` | `ProductImageResponse` | products |
| `GET` | `/api/products/{product_id}/matches` | Bearer JWT | `-` | `array` | buyer-matching |
| `POST` | `/api/products/{product_id}/matches` | Bearer JWT | `-` | `array` | buyer-matching |
| `POST` | `/api/voice/end` | Bearer JWT | `VoiceEndRequest` | `VoiceEndResponse` | ai-voice |
| `POST` | `/api/voice/start` | Bearer JWT | `VoiceStartRequest` | `VoiceStartResponse` | ai-voice |
| `GET` | `/health` | Public | `-` | `object` | health |

## Identified Frontend Convenience Gaps (Non-Blocking)
- `GET /api/products`: Currently returns all published listings (or `mine=true` for artisans); adding `q`, `region`, `category`, `page`, and `page_size` pagination will improve UX as inventory grows.
- Admin bootstrap CLI: `POST /api/auth/register` intentionally blocks `admin` registration (`422` / `403`); initial admin accounts must be provisioned directly in DB/CLI.
