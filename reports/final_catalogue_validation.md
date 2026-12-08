# WeaveID — Final Catalogue & Asset Validation Report

## 1. Extracted Batch Folders (Preserved Untouched)
- `batch01/`: `25` images (`W001`–`W025`)
- `batch02/`: `25` images (`W026`–`W050`)
- `batch03/`: `25` images (`W051`–`W075`)
- `batch04/`: `25` images (`W076`–`W100`, including Everyday Sarees `W091`–`W099`)
- `batch05/`: `23` images (`W101`–`W123`)
- **Total Batch Files:** `123`

## 2. Database & Manifest Integrity (`assets/catalogue_manifest.csv` -> `catalogue_items`)
- **Manifest Rows:** `123`
- **SQLite Rows:** `123` (`123` priced with `reference_price_paise > 0`)
- **Missing Files Under `assets/clothing/`:** `0`
- **Pillow Image Decode Verification:** `123 / 123` OK (`fail=[]`)
- **Duplicate `image_sha256` Hashes:** `0` (`dup_sha={}`)
- **Live HTTP Serving (`test_phase10_catalogue_and_sync.py`):** `123 / 123` `image_url` paths returned HTTP `200`.

## 3. Collection Breakdown & Everyday Sarees Verification
| Collection ID | DB Count | Notes |
| --- | ---: | --- |
| `regional_state` | 56 | 28 Indian States |
| `regional_union_territory` | 16 | 8 Union Territories |
| `signature_sarees` | 9 | Kept strictly distinct from Everyday Sarees |
| `signature_kurtas` | 9 | Traditional men's kurtas |
| `everyday_sarees` | 9 | `W091` Plain cotton saree .. `W099` Striped saree (Batch04) |
| `everyday_womenswear` | 9 | Breathable daily women's wear |
| `everyday_menswear` | 9 | Breathable daily men's wear |
| `festive` | 6 | Festive weaves |
| **Total** | **123** | Exact match with expected taxonomy |

## 4. Root Cause Fixed
- Previously, navigation links in `BuyerLayout.tsx` and `BuyerHomePage.tsx` queried `?collection=everyday`, returning `0` items against DB values `everyday_sarees` / `everyday_womenswear` / `everyday_menswear`. Fixed via group alias resolution in `backend/app/routers/catalogue.py`, dedicated `Everyday Sarees` nav links, and 8-collection filter buttons in `BuyerCataloguePage.tsx`.
