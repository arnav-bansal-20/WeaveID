# WeaveID Physical Fabric Capture & Manual Testing Guide

## 1. Recommended Registration Photographs (Per Physical Piece)
WeaveID supports registering multiple photographs for the same product (`product_id`) using distinct `piece_code` and `region_label` values:
1. **Overall view (`region_label="overall"`):** Full garment or saree spread flat in even daylight.
2. **Close-up weave texture (`region_label="weave_closeup"`):** Sharp macro/close-up showing individual warp/weft thread spacing and irregularities (20–30 cm distance, no digital zoom).
3. **Distinctive border or motif (`region_label="border"` / `"pallu"`):** A clear corner motif, selvedge, or pallu intersection that serves as an easy visual landmark for re-photography.

---

## 2. Verification Capture Guidance (For Buyers / Delivery Check)
- Photograph the **same physical region** (e.g., the registered border corner or marked close-up patch).
- Use bright, diffuse natural daylight or indoor lighting; avoid harsh flash glare, heavy shadows, or motion blur.
- Ensure resolution is at least `256x256` pixels (standard phone camera photos are recommended) and keep the fabric flat.
- **Do not** re-upload the seller's original listing photo—exact file duplicates trigger `POSSIBLE_REUSED_IMAGE`.

---

## 3. Manual Testing Procedure with Real Cloth Photographs

1. Open the isolated verification UI in your browser:
   **http://127.0.0.1:8000/fingerprint-demo**
   *(or use Swagger UI at http://127.0.0.1:8000/docs)*
2. Click **Authenticate & Prepare Demo Product** to log in and create/reuse a test product.
3. **Register Reference Swatches:**
   - Upload your close-up or border photo of **Cloth A** (`region_label="border"`).
   - Note the assigned `fingerprint_id`.
4. **Test Same-Cloth Verification:**
   - Capture a *new* photo of the **same region of Cloth A** under slightly different lighting or a 10°–20° angle.
   - Upload it in Step 3 (`Verify Photograph`) and record the returned `verification_status`, `ransac_inlier_count`, `dinov2_similarity`, and matched-keypoint visualization image.
5. **Test Hard Negatives (Different Piece, Similar Design):**
   - Capture a photo of **Cloth B** (a different cloth of a similar weave/pattern or color).
   - Verify it against Cloth A's `fingerprint_id` and confirm it returns `MISMATCH` or `UNCERTAIN` (never `MATCH`).
6. Keep physical test logs separate from synthetic dataset evaluations.
