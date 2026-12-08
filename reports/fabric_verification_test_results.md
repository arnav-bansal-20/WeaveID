# WeaveID Phase 7 — Fabric Verification Engine & Shared `/verify` Test Results

## 1. Architecture Verified Across Backend & Frontend
- **Single Shared Verification UI ([VerificationCentrePage.tsx](file:///C:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/frontend/src/pages/common/VerificationCentrePage.tsx)):** Accessible to both `artisan` (registration + verification) and `buyer` (authorized order lookup + verification + history + delivery acceptance / dispute actions).
- **Algorithms Wired:** Exact SHA-256 duplicate detection, OpenCV blur/brightness/resolution preprocessing gates, SIFT + ORB keypoint matching, RANSAC homography geometric verification, DINOv2 deep visual embeddings + FAISS search index (`backend/tests/test_fabric_fingerprinting.py`, `backend/tests/test_phase7_fullstack_verification.py`).
- **Authorized Reference Photo Delivery:** Buyer/Seller swatch preview loads via `GET /api/fingerprints/{fingerprint_id}/image` (`_authorize_fingerprint_access`), never exposing `/storage/fingerprints` publicly.

## 2. Automated Verification Test Cases Passed
| Scenario Tested | Image Input Used | Backend Outcome | Frontend Behaviour Verified |
| --- | --- | --- | --- |
| Seller Registration (`POST /api/fingerprints/register`) | `HandloomGCN/Our_Handloom_Dataset/Image_1.jpg` | `201 Created`, SIFT/ORB/DINOv2 indexed | Plays raw uncompressed upload (`preserveFingerprintQuality=true`), attaches cleanly during Seller dispatch |
| Same-Image Duplicate (`exact_duplicate=True`) | Exact bytes of registered `HandloomGCN` photo | `POSSIBLE_REUSED_IMAGE` | Red warning banner + plain-language prompt to retake fresh live parcel photograph |
| Overlapping Transformed Swatch | 92% cropped + shifted high-res patch of `Image_1.jpg` | `MATCH` / `UNCERTAIN` | Displays matching status + plain-language guidance without auto-releasing escrow funds |
| Different Garment Comparison | `Neural-Loom/saree body/IMG_20180824_200147.jpg` | `MISMATCH` | Red mismatch card offering retake, manual review (`acceptDelivery(true)`), or `Raise Dispute & Freeze Escrow` |
| Poor-Quality Photo (Dark / Blurry / Tiny) | `120x120` blurred dark JPEG (`brightness < threshold`) | `INSUFFICIENT_IMAGE_QUALITY` | Plain-language lighting/focus instructions without crashing |
| Technical Metrics Default Hiding | Verified inside Playwright Chromium | N/A (UI design rule) | `RANSAC Inliers:` count is `0` on initial result render; reveals SIFT/ORB/RANSAC/DINOv2 + visualization only after clicking **Show Advanced Details** |
| Non-Auto-Release Escrow Enforcement | Delivery verified cleanly without `confirm_receipt` / `accept_delivery` | Escrow remains `AWAITING_DELIVERY_VERIFICATION` | Confirmed in pytest (`esc_now["status"] != "COMPLETED"`): CV similarity alone **never** releases escrow payout |
| Verification History & AI Explanations | Attempt sequence on `/verify` | Stored in `verification_records` | History cards auto-refresh (`refetchHistory()`) and AI explanations stay grounded in real backend outcome |

## 3. Manual Physical Scope Boundary
- Live smartphone re-photography of a physical woven saree under natural room lighting remains `MANUAL_TEST_REQUIRED` (see `reports/voice_manual_testing_checklist.md`). As noted in the UI boundary notice, visual image matching checks visual weave consistency and **never proves handloom manufacture or fiber purity**.
