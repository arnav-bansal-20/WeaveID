# WeaveID Buyer Matching Evaluation (Sambalpuri Ikat Reference Scenario)

## Scenario Parameters
- **Product:** Sambalpuri Ikat cotton saree (`available_stock=10`, `production_cost=₹2,200`, `asking=₹3,500`, `floor=₹3,000`, `max_discount=10%`, `manufacturing_verification_status=unverified`, `commission=5%`).
- **Minimum Permitted Selling Price:** `max(₹3,000, ₹3,500 × 0.90) = ₹3,150` (`315,000` paise).

## Measured Matching Results Against Original 30 Simulated Buyers (`WB001`–`WB030`)

| Buyer ID | City / Type | Requested Product & Constraints | Classification | Score | Proposed Qty / Unit Price | Explanation |
|---|---|---|---|---:|---|---|
| **WB004** | Bhubaneswar / retailer | Sambalpuri Ikat saree, cotton, ₹3,200–₹4,500, qty `5–15`, `any` | `FULLY_ELIGIBLE` | `100` | `10` @ `₹3,500` | Exact category/style/fabric, asking fits budget, full lot fits (`40+20+20+15+5`) |
| **WB027** | Pune / individual | Sambalpuri Ikat saree, cotton, ₹3,000–₹4,000, qty `1–2`, `any` | `PARTIAL_QUANTITY_MATCH` | `90` | `2` @ `₹3,500` | Partial quantity (`max 2 < stock 10`), asking fits budget (`40+20+20+5+5`) |
| **WB023** | Bengaluru / boutique | Sambalpuri Ikat saree, cotton, ₹3,500–₹5,000, qty `3–12`, `verified handwoven required` | `CONDITIONAL_MATCH` | `0` | `10` @ `₹3,500` | Blocked on missing verified handwoven manufacturing proof; not scored as eligible |
| **WB025** | Bhubaneswar / wholesaler | Sambalpuri Ikat saree, cotton, ₹2,500–₹3,300, qty `20–60`, `any` | `INELIGIBLE` | `0` | `0` | Minimum quantity `20` exceeds available stock `10` |

*Discrepancies:* None — all 4 benchmark buyer profiles matched the original source files and expected classifications without modifying any buyer records.
