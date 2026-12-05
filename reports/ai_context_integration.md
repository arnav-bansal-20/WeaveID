# WeaveID — AI Context Integration Architecture

## 1. End-to-End Context Propagation Flow

```
Active Page (e.g. /buyer/catalogue/W003, /buyer/products/:id, /seller/buyers, /verify)
  └─> AiAssistantWidget props:
        { catalogueId, productId, orderId, escrowId, negotiationId,
          fingerprintId, verificationId, currentPage, contextSummaryLabel }
  └─> On contextKey change (e.g. W003 -> W001 or Logout):
        resets sessionId = null, clears prior messages, updates Active AI Context badge
  └─> POST /api/chat | /api/chat/tool-action | /api/chat/analyze-image | /api/voice/start
  └─> FastAPI Backend (ai_context_service.build_structured_backend_context):
        1. Validates JWT & resource ownership/publication rules (HTTP 403/404 on unauthorized IDs)
        2. Queries SQLite for verified records (CatalogueItem, Product, Inventory, BuyerMatch, Order, EscrowAccount, FabricFingerprint, VerificationRecord)
        3. Sanitizes untrusted free-text record fields (description, notes, pricing_source)
        4. Enforces role persona & strict secret exclusion (cost/floor omitted from prompts)
        5. Sends structured snapshot + user question + language preference to Lyzr Core Agent
```

## 2. Page-by-Page Context Mapping

| Page Component | `current_page` | Passed Identifiers | Quick Actions Displayed |
| --- | --- | --- | --- |
| `BuyerCatalogueDetailPage` | `buyer-catalogue-detail` | `catalogueId` (`W001`–`W123`) | Tell Me About This Cloth, Explain Its Price, Find Similar Clothing |
| `BuyerProductDetailPage` | `buyer-product-detail` | `productId`, `catalogueId` | Tell Me About This Cloth, Explain Its Price, Find Similar Clothing |
| `BuyerOrderDetailPage` | `buyer-order-detail` | `orderId`, `escrowId` | Check Payment / Escrow Status |
| `BuyerEscrowPage` | `buyer-escrow-detail` | `orderId`, `escrowId` | Check Payment / Escrow Status |
| `BuyerAssistantPage` | `buyer-assistant` | User-scoped buyer requirements & recent orders | Track My Orders, Check Payment / Escrow Status |
| `VerificationCentrePage` | `fabric-verification` | `orderId`, `fingerprintId`, `verificationId` | How to Take a Photo, Explain Verification Result, Retake Photograph (+ Escrow if `orderId`) |
| `SellerHomePage` | `seller-home` | Portfolio & escrow earnings summary | How Much Money Received?, My Listings & Tasks |
| `SellerVoiceProductPage` | `seller-product-create` | `productId` (once created) | Seller guidance / Product tools once drafted |
| `SellerBuyersPage` | `seller-buyers` | `productId` | Find Buyers, Suggest a Price, Check Stock |
| `SellerEscrowPage` | `seller-escrow-detail` | `orderId`, `escrowId` | Check Payment / Escrow Status, How Much Money Received? |
| `SellerAssistantPage` | `seller-assistant` | Seller portfolio & earnings summary | How Much Money Received?, My Listings & Tasks |

## 3. Catalogue Showcase vs. Live Artisan Listing Honesty

When `catalogue_id` (e.g., `W003`) is inspected:
- Backend sets `availability_type: "ILLUSTRATIVE_CATALOGUE_REFERENCE"`, `pricing_status: "SIMULATED_DEMO_PRICE"`, and queries published artisan listings matching `catalogue_reference_id`, region, category, or style.
- If zero live listings share `catalogue_reference_id == "W003"`, `directly_purchasable_as_selected_item: false` prevents the AI from claiming immediate checkout availability and guides the buyer to post a Buyer Requirement or view similar artisan listings.
