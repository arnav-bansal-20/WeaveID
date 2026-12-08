# WeaveID Catalogue & Dataset Audit

## 1. Clothing Catalogue Validation (`W001`–`W123`)
- **Manifest Rows:** `123` (`0` duplicates, missing expected IDs: `[]`)
- **Files on Disk (`assets/clothing/`):** `123` `.webp` files (`0` unmanifested files)
- **Pillow Image Decode & Hash Audit:** `0` corrupt files, `0` missing files, `0` duplicate SHA-256 images
- **Illustration Attribution Check:** `0` unlabeled entries — all `123` DB `catalogue_items` rows carry `status="generated_illustration_unverified"`, `is_ai_generated=True`, `origin_verified=False`.
- **Live HTTP Endpoint Check (`http://127.0.0.1:8000`):**
  - `GET /api/catalogue?page=1&page_size=200`: `123` returned
  - Filters tested: `q=Sambalpuri` -> `2`, `region=Odisha` -> `2`, `gender=women` -> `66`, `collection=signature_sarees` -> `9`
  - All `123` `/assets/clothing/...webp` URLs returned HTTP `200` (`image/webp`) in `281.5 ms`.

> [!NOTE]
> Cultural accuracy of garment names and state pairings is **not** claimed from filenames alone; all 123 entries remain explicitly tagged `generated_illustration_unverified`.

## 2. Textile Research Datasets (`datasets/`)

| Dataset | Image Files | Total Files | Non-Image Metadata Files | W001–W123 Contamination |
| --- | ---: | ---: | --- | --- |
| `TextileClass-7` | 6284 | 6286 | `README.dataset.txt`, `README.roboflow.txt` | None (0 matches) |
| `Fabric-WeaveNet` | 2000 | 2000 | Directory class splits (`train`/`val`/`test`) | None (0 matches) |
| `HandloomGCN` | 3200 | 3200 | Class folders (`Our_*_Handloom_Dataset`) | None (0 matches) |
| `Neural-Loom` | 353 | 353 | Subfolder labels (`saree body`, `Mekhela chador body`) | None (0 matches) |
| **Total** | **11837** | **11839** | Labels encoded in directory structure | **0 mixed files** |
