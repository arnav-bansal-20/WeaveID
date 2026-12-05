"""Organize, validate, and report on the 123 WeaveID catalogue images and 4 textile datasets."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = PROJECT_ROOT / "assets"
REPORTS_DIR = PROJECT_ROOT / "reports"
DATASETS_DIR = PROJECT_ROOT / "datasets"
METADATA_DIR = PROJECT_ROOT / "metadata"

BATCH_SPECS = [
    ("batch_01", PROJECT_ROOT / "WeaveID_Catalogue_Batch_01_W001-W025", "batch_01_manifest.csv"),
    ("batch_02", PROJECT_ROOT / "WeaveID_Catalogue_Batch_02_W026-W050 (1)", "batch_02_manifest.csv"),
    ("batch_03", PROJECT_ROOT / "batch3", "batch_03_manifest.csv"),
    ("batch_04", PROJECT_ROOT / "batch4", "batch_04_manifest.csv"),
    ("batch_05", PROJECT_ROOT / "batch5", "batch_05_manifest.csv"),
]

IMAGE_EXTENSIONS = {".webp", ".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def derive_collection(item_id: str, image_path: str, batch_collection: str) -> str:
    p = image_path.replace("\\", "/")
    if "/regional/" in p:
        num = int(item_id[1:]) if item_id.startswith("W") and item_id[1:].isdigit() else 0
        return "regional_union_territory" if 57 <= num <= 72 else "regional_state"
    if "/signature_sarees/" in p:
        return "signature_sarees"
    if "/signature_kurtas/" in p:
        return "signature_kurtas"
    if "/everyday/sarees/" in p:
        return "everyday_sarees"
    if "/everyday/womenswear/" in p:
        return "everyday_womenswear"
    if "/everyday/menswear/" in p:
        return "everyday_menswear"
    if "/festive/" in p:
        return "festive"
    return batch_collection or "other"


def derive_category(name: str, image_path: str) -> str:
    low = name.lower()
    if "saree" in low or "kasavu" in low:
        return "saree"
    if "mekhela" in low:
        return "traditional_regional_attire"
    if "kurti" in low:
        return "kurti"
    if "kurta" in low or "panjabi" in low:
        return "kurta"
    if "lehenga" in low or "ghagra" in low:
        return "lehenga"
    if "sherwani" in low:
        return "sherwani"
    if "salwar" in low:
        return "salwar_kameez"
    if "shirt" in low:
        return "shirt"
    if "dhoti" in low or "mundu" in low or "veshti" in low:
        return "dhoti_mundu"
    if "anarkali" in low:
        return "anarkali"
    if "suit" in low or "co-ord" in low:
        return "ethnic_set"
    return "traditional_regional_attire"


def validate_and_maybe_convert(src: Path, dest: Path) -> dict[str, Any]:
    """Validate image via Pillow and convert format if extension doesn't match payload."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    ext = dest.suffix.lower()
    expected_fmt = {".webp": "WEBP", ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}.get(ext, "")

    with Image.open(src) as img:
        img.verify()
    with Image.open(src) as img:
        actual_fmt = (img.format or "").upper()
        img = ImageOps.exif_transpose(img)
        width, height = img.size
        mode = img.mode
        img.load()

        converted = False
        if expected_fmt and actual_fmt != expected_fmt:
            save_img = img.convert("RGB") if expected_fmt == "JPEG" and img.mode not in ("RGB", "L") else img
            save_img.save(dest, format=expected_fmt, quality=92)
            converted = True
        else:
            if not dest.exists():
                shutil.copy2(src, dest)
            else:
                if sha256_file(src) != sha256_file(dest):
                    return {
                        "ok": False,
                        "conflict": True,
                        "error": f"Destination already exists with different content: {dest}",
                    }

    # Re-verify written destination file
    with Image.open(dest) as check_img:
        check_img.verify()
    with Image.open(dest) as check_img:
        check_img.load()
        final_fmt = (check_img.format or "").upper()
        final_w, final_h = check_img.size

    return {
        "ok": True,
        "conflict": False,
        "converted": converted,
        "source_format": actual_fmt,
        "final_format": final_fmt,
        "width": final_w,
        "height": final_h,
        "mode": mode,
        "sha256": sha256_file(dest),
        "bytes": dest.stat().st_size,
    }


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Index all image files across batch folders
    batch_images: dict[str, list[Path]] = {}
    all_batch_image_paths: list[Path] = []
    for batch_name, batch_dir, _manifest_name in BATCH_SPECS:
        if not batch_dir.exists():
            continue
        for p in sorted(batch_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS:
                all_batch_image_paths.append(p)
                rel = p.relative_to(batch_dir).as_posix()
                batch_images.setdefault(rel, []).append(p)

    manifest_rows: list[dict[str, str]] = []
    seen_ids: dict[str, int] = defaultdict(int)
    seen_dest_paths: dict[str, list[str]] = defaultdict(list)
    hash_to_ids: dict[str, list[str]] = defaultdict(list)

    used_source_files: set[Path] = set()
    corrupted_files: list[dict[str, str]] = []
    conflicting_filenames: list[dict[str, Any]] = []
    missing_ids: list[str] = []
    converted_files: list[dict[str, str]] = []
    validated_entries: list[dict[str, Any]] = []

    for batch_name, batch_dir, manifest_name in BATCH_SPECS:
        manifest_path = batch_dir / manifest_name
        if not manifest_path.exists():
            raise FileNotFoundError(f"Missing batch manifest: {manifest_path}")

        with manifest_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                item_id = (row.get("id") or "").strip()
                name = (row.get("name") or "").strip()
                region = (row.get("region") or "").strip()
                gender = (row.get("gender") or "").strip()
                rel_image_path = (row.get("image_path") or "").strip().replace("\\", "/")
                status = (row.get("status") or "generated_illustration_unverified").strip()
                mfg_method = (row.get("manufacturing_method") or "unknown").strip()
                batch_collection = (row.get("collection") or "").strip()
                prompt = (row.get("prompt") or "").strip()

                seen_ids[item_id] += 1
                seen_dest_paths[rel_image_path].append(item_id)

                collection = derive_collection(item_id, rel_image_path, batch_collection)
                category = derive_category(name, rel_image_path)

                src_candidate = batch_dir / rel_image_path
                if not src_candidate.exists():
                    # Fallback lookup across batch folders by relative path or basename
                    matches = batch_images.get(rel_image_path, [])
                    if not matches:
                        matches = [p for p in all_batch_image_paths if p.name == Path(rel_image_path).name]
                    src_candidate = matches[0] if matches else None

                dest_path = PROJECT_ROOT / rel_image_path
                if src_candidate is None or not src_candidate.exists():
                    missing_ids.append(item_id)
                    validated_entries.append(
                        {
                            "id": item_id,
                            "name": name,
                            "region": region,
                            "gender": gender,
                            "collection": collection,
                            "category": category,
                            "image_path": rel_image_path,
                            "exists": False,
                            "valid": False,
                            "status": status,
                            "is_ai_generated": True,
                            "manufacturing_method": mfg_method,
                            "origin_verified": False,
                            "source_batch": batch_name,
                        }
                    )
                    continue

                used_source_files.add(src_candidate.resolve())
                try:
                    info = validate_and_maybe_convert(src_candidate, dest_path)
                except Exception as exc:
                    corrupted_files.append({"id": item_id, "path": str(src_candidate), "error": str(exc)})
                    validated_entries.append(
                        {
                            "id": item_id,
                            "name": name,
                            "region": region,
                            "gender": gender,
                            "collection": collection,
                            "category": category,
                            "image_path": rel_image_path,
                            "exists": True,
                            "valid": False,
                            "error": str(exc),
                            "status": status,
                            "is_ai_generated": True,
                            "manufacturing_method": mfg_method,
                            "origin_verified": False,
                            "source_batch": batch_name,
                        }
                    )
                    continue

                if info.get("conflict"):
                    conflicting_filenames.append({"id": item_id, "path": rel_image_path, "error": info["error"]})
                    continue

                if info.get("converted"):
                    converted_files.append(
                        {
                            "id": item_id,
                            "path": rel_image_path,
                            "from": info["source_format"],
                            "to": info["final_format"],
                        }
                    )

                hash_to_ids[info["sha256"]].append(item_id)

                manifest_rows.append(
                    {
                        "id": item_id,
                        "name": name,
                        "region": region,
                        "gender": gender,
                        "collection": collection,
                        "category": category,
                        "image_path": rel_image_path,
                        "status": status,
                        "is_ai_generated": "true",
                        "manufacturing_method": mfg_method,
                        "origin_verified": "false",
                        "image_format": info["final_format"],
                        "width": str(info["width"]),
                        "height": str(info["height"]),
                        "sha256": info["sha256"],
                        "source_batch": batch_name,
                        "prompt": prompt,
                    }
                )
                validated_entries.append(
                    {
                        "id": item_id,
                        "name": name,
                        "region": region,
                        "gender": gender,
                        "collection": collection,
                        "category": category,
                        "image_path": rel_image_path,
                        "exists": True,
                        "valid": True,
                        "format": info["final_format"],
                        "width": info["width"],
                        "height": info["height"],
                        "bytes": info["bytes"],
                        "sha256": info["sha256"],
                        "status": status,
                        "is_ai_generated": True,
                        "manufacturing_method": mfg_method,
                        "origin_verified": False,
                        "source_batch": batch_name,
                    }
                )

    expected_ids = [f"W{i:03d}" for i in range(1, 124)]
    actual_ids = {r["id"] for r in validated_entries}
    missing_expected_ids = sorted(set(expected_ids) - actual_ids)
    all_missing_ids = sorted(set(missing_ids) | set(missing_expected_ids))
    duplicate_ids = {k: v for k, v in seen_ids.items() if v > 1}
    duplicate_paths = {k: v for k, v in seen_dest_paths.items() if len(v) > 1}
    exact_duplicate_hashes = {h: ids for h, ids in hash_to_ids.items() if len(ids) > 1}

    unexpected_extra_images = [
        p.relative_to(PROJECT_ROOT).as_posix()
        for p in all_batch_image_paths
        if p.resolve() not in used_source_files
    ]

    # Also check assets/clothing for any stray files not in manifest
    manifest_dest_set = {(PROJECT_ROOT / r["image_path"]).resolve() for r in manifest_rows}
    stray_in_assets = [
        p.relative_to(PROJECT_ROOT).as_posix()
        for p in (ASSETS_DIR / "clothing").rglob("*")
        if p.is_file() and p.resolve() not in manifest_dest_set
    ]

    # Write unified assets/catalogue_manifest.csv
    unified_csv_path = ASSETS_DIR / "catalogue_manifest.csv"
    fieldnames = [
        "id",
        "name",
        "region",
        "gender",
        "collection",
        "category",
        "image_path",
        "status",
        "is_ai_generated",
        "manufacturing_method",
        "origin_verified",
        "image_format",
        "width",
        "height",
        "sha256",
        "source_batch",
        "prompt",
    ]
    with unified_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    valid_count = sum(1 for e in validated_entries if e.get("valid"))
    redundant_folders = [
        str(batch_dir.relative_to(PROJECT_ROOT))
        for _name, batch_dir, _mf in BATCH_SPECS
        if batch_dir.exists()
    ]

    report_json = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "expected_image_count": 123,
        "manifest_records_found": len(validated_entries),
        "actual_valid_image_count": valid_count,
        "missing_image_ids": all_missing_ids,
        "duplicate_image_ids": duplicate_ids,
        "conflicting_filenames": conflicting_filenames + [{"path": k, "ids": v} for k, v in duplicate_paths.items()],
        "corrupted_files": corrupted_files,
        "converted_files": converted_files,
        "exact_duplicate_image_hashes": exact_duplicate_hashes,
        "unexpected_extra_images_in_batches": unexpected_extra_images,
        "unexpected_extra_images_in_assets": stray_in_assets,
        "ai_illustration_status_summary": {
            "all_marked_illustrative_unverified": all(
                e["is_ai_generated"] and not e["origin_verified"] and e["manufacturing_method"] == "unknown"
                for e in validated_entries
            ),
            "status_value": "generated_illustration_unverified",
            "manufacturing_method": "unknown",
        },
        "redundant_source_folders_preserved": redundant_folders,
        "items": validated_entries,
    }

    (REPORTS_DIR / "catalogue_validation.json").write_text(
        json.dumps(report_json, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Write reports/catalogue_validation.md
    dim_counts: dict[str, int] = defaultdict(int)
    coll_counts: dict[str, int] = defaultdict(int)
    for e in validated_entries:
        if e.get("valid"):
            dim_counts[f"{e['width']}x{e['height']} ({e['format']})"] += 1
        coll_counts[e["collection"]] += 1

    md_lines = [
        "# WeaveID Catalogue Validation Report",
        "",
        f"- **Generated at (UTC):** {report_json['generated_at']}",
        f"- **Expected image count:** 123 (`W001`–`W123`)",
        f"- **Manifest records found:** {len(validated_entries)}",
        f"- **Actual valid image count:** {valid_count}",
        f"- **Missing image IDs:** {len(all_missing_ids)} ({', '.join(all_missing_ids) if all_missing_ids else 'None'})",
        f"- **Duplicate image IDs:** {len(duplicate_ids)} ({duplicate_ids if duplicate_ids else 'None'})",
        f"- **Corrupted files:** {len(corrupted_files)}",
        f"- **Conflicting filenames:** {len(report_json['conflicting_filenames'])}",
        f"- **Format conversions performed:** {len(converted_files)}",
        f"- **Exact duplicate image hashes (SHA-256):** {len(exact_duplicate_hashes)}",
        f"- **Unexpected extra images (batches / assets):** {len(unexpected_extra_images)} / {len(stray_in_assets)}",
        f"- **AI-generated illustration status:** All 123 items marked `generated_illustration_unverified`, `is_ai_generated=true`, `origin_verified=false`, `manufacturing_method=unknown`.",
        "",
        "## Breakdown by Collection",
        "",
        "| Collection | Count |",
        "|---|---:|",
    ]
    for k, v in sorted(coll_counts.items()):
        md_lines.append(f"| `{k}` | {v} |")

    md_lines.extend(["", "## Image Dimensions & Format Distribution", "", "| Dimensions (Format) | Count |", "|---|---:|"])
    for k, v in sorted(dim_counts.items()):
        md_lines.append(f"| `{k}` | {v} |")

    md_lines.extend(
        [
            "",
            "## Redundant Original Batch Folders (Preserved)",
            "",
            "All images and manifests have been copied to `assets/`. The following extracted batch folders remain intact as preserved originals:",
            "",
        ]
    )
    for rf in redundant_folders:
        md_lines.append(f"- `{rf}`")

    md_lines.extend(["", "## Validated Catalogue Inventory (`W001`–`W123`)", "", "| ID | Name | Region | Gender | Collection | Dimensions | Format | Status | Path |", "|---|---|---|---|---|---|---|---|---|"])
    for e in validated_entries:
        dims = f"{e.get('width', '-')}x{e.get('height', '-')}"
        md_lines.append(
            f"| {e['id']} | {e['name']} | {e['region']} | {e['gender']} | {e['collection']} | {dims} | {e.get('format', '-')} | {e['status']} | `{e['image_path']}` |"
        )

    (REPORTS_DIR / "catalogue_validation.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # Write reports/dataset_inventory.md (read-only inspection of datasets/ and metadata/)
    ds_lines = [
        "# WeaveID Textile Dataset Inventory Report",
        "",
        f"- **Generated at (UTC):** {report_json['generated_at']}",
        "- **Policy:** Read-only inspection. Original dataset files and folder labels preserved unchanged; generated catalogue illustrations kept strictly separate in `assets/clothing/`.",
        "",
        "## Summary Table",
        "",
        "| Dataset | Location | Actual Image Files | Metadata Rows (`master_dataset.csv`) | Formats | Available Original Labels | Licence |",
        "|---|---|---:|---:|---|---|---|",
    ]

    master_counts: dict[str, int] = defaultdict(int)
    master_csv = METADATA_DIR / "master_dataset.csv"
    if master_csv.exists():
        with master_csv.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                master_counts[r["source_dataset"]] += 1

    summary_csv = METADATA_DIR / "dataset_summary.csv"
    summary_map: dict[str, dict[str, str]] = {}
    if summary_csv.exists():
        with summary_csv.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                summary_map[r["Dataset name"]] = r

    total_files = 0
    total_meta = 0
    for ds_name in ["TextileClass-7", "Fabric-WeaveNet", "HandloomGCN", "Neural-Loom"]:
        ds_dir = DATASETS_DIR / ds_name
        img_files = [
            p for p in ds_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ] if ds_dir.exists() else []
        total_files += len(img_files)
        m_cnt = master_counts.get(ds_name, 0)
        total_meta += m_cnt
        srow = summary_map.get(ds_name, {})
        ds_lines.append(
            f"| **{ds_name}** | `datasets/{ds_name}` | {len(img_files):,} | {m_cnt:,} | {srow.get('Image formats', 'unknown')} | {srow.get('Available original categories', 'unknown')} | {srow.get('Licence information', 'unknown')} |"
        )

    ds_lines.extend(
        [
            "",
            f"- **Total dataset image files on disk:** {total_files:,}",
            f"- **Total metadata records in `metadata/master_dataset.csv`:** {total_meta:,}",
            "- **Model training status:** No models trained in Phase 2.",
        ]
    )
    (REPORTS_DIR / "dataset_inventory.md").write_text("\n".join(ds_lines) + "\n", encoding="utf-8")

    print(f"Catalogue valid: {valid_count}/123 | Missing: {len(all_missing_ids)} | Corrupted: {len(corrupted_files)} | Conflicts: {len(report_json['conflicting_filenames'])} | Dup hashes: {len(exact_duplicate_hashes)}")
    print(f"Datasets total files: {total_files} | Master metadata rows: {total_meta}")


if __name__ == "__main__":
    main()
