"""Import validated catalogue manifest CSV into catalogue_items without creating false artisan listings."""

from __future__ import annotations

import csv
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.marketplace import CatalogueItem
from app.services.catalogue_pricing import enrich_catalogue_attributes


def import_catalogue_from_csv(db: Session, manifest_path: Path) -> int:
    if not manifest_path.exists():
        raise FileNotFoundError(f"Catalogue manifest not found: {manifest_path}")

    count = 0
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            item_id = (row.get("id") or "").strip()
            if not item_id:
                continue

            name = (row.get("name") or "").strip()
            region = (row.get("region") or "").strip()
            gender = (row.get("gender") or "").strip()
            collection = (row.get("collection") or "").strip()
            category = (row.get("category") or "").strip()

            enriched = enrich_catalogue_attributes(
                item_id=item_id,
                name=name,
                region=region,
                gender=gender,
                collection=collection,
                category=category,
            )

            existing = db.get(CatalogueItem, item_id)
            attrs = {
                "name": name,
                "region": region,
                "gender": gender,
                "collection": collection,
                "category": category,
                "image_path": (row.get("image_path") or "").strip(),
                "status": (row.get("status") or "generated_illustration_unverified").strip(),
                "is_ai_generated": str(row.get("is_ai_generated", "true")).lower() == "true",
                "manufacturing_method": (row.get("manufacturing_method") or "unknown").strip(),
                "origin_verified": str(row.get("origin_verified", "false")).lower() == "true",
                "image_format": (row.get("image_format") or "WEBP").strip(),
                "image_width": int(row.get("width") or 0),
                "image_height": int(row.get("height") or 0),
                "image_sha256": (row.get("sha256") or "").strip(),
                "source_batch": (row.get("source_batch") or "").strip(),
                "prompt": (row.get("prompt") or "").strip(),
                "reference_price_paise": enriched.reference_price_paise,
                "min_reference_price_paise": enriched.min_reference_price_paise,
                "max_reference_price_paise": enriched.max_reference_price_paise,
                "currency": enriched.currency,
                "pricing_source": enriched.pricing_source,
                "pricing_status": enriched.pricing_status,
                "fabric_material": enriched.fabric_material,
                "textile_style": enriched.textile_style,
                "description": enriched.description,
            }
            if existing is None:
                db.add(CatalogueItem(id=item_id, **attrs))
            else:
                for k, v in attrs.items():
                    setattr(existing, k, v)
            count += 1

    db.commit()
    return count
