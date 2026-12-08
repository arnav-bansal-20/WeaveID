# WeaveID Buyer Matching Architecture

## 1. Overview
The deterministic buyer matching engine (`backend/app/services/matching_engine.py`) matches artisan products against active database records in `buyer_requirements` + `buyer_profiles` (`30` imported simulated buyers `WB001`–`WB030` plus any real registered buyers).

## 2. Hard Eligibility Gates (Evaluated Before Scoring)
1. **Buyer Activity:** `buyer_profile.status` active/simulated and `requirement.is_active == True`.
2. **Product & Textile Style:** Controlled vocabulary matching (`CATEGORY_KEYWORDS`, `STYLE_SYNONYMS`)—never silently substitutes unrelated textiles.
3. **Fabric Material:** Exact/controlled compatibility (`silk blend` never silently satisfies `pure silk`).
4. **Stock Overlap:** `available_stock > 0` and `requirement.quantity_min <= available_stock`.
5. **Pricing Compatibility:** `requirement.budget_max_paise >= minimum_permitted_price_paise`, where `minimum_permitted_price_paise = max(floor, ceil(asking * (1 - max_discount / 100)))`. Asking price is preferred when inside buyer budget; confidential artisan floor/cost/discount are never disclosed to buyers.
6. **Manufacturing Authentication:** Verified handwoven requirement (`authentication_required=True`) triggers `CONDITIONAL_MATCH` (score `0`) when product status is `unverified`.

## 3. Compatibility Score (100 Points Max — Eligible Matches Only)
- **Product & Textile Compatibility:** `40` pts
- **Fabric Compatibility:** `20` pts
- **Price Compatibility:** `20` pts (asking fits budget) or `10` pts (permitted negotiated price fits)
- **Quantity Compatibility:** `15` pts (full available stock fits `[qmin, qmax]`) or `5` pts (partial quantity order)
- **Manufacturing Preference:** `5` pts

*Compatibility scores rank eligibility fit and are not probabilities of sale.*

## 4. Stale Snapshot Detection
`BuyerMatch` persists `product_snapshot_updated_at`. If the product is edited afterward, `is_stale` becomes `True` and negotiations cannot be opened from stale matches until refreshed via `POST /api/products/{product_id}/matches`.
