"""Seed default roles, the 123 validated catalogue items, and the 30 simulated buyer profiles."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.user import Role  # noqa: E402
from app.services.buyer_importer import import_simulated_buyers  # noqa: E402
from app.services.catalogue_importer import import_catalogue_from_csv  # noqa: E402


def ensure_roles(db) -> None:
    for role_name, desc in (
        ("artisan", "Weaver or handloom artisan seller"),
        ("buyer", "Registered marketplace buyer"),
        ("admin", "Platform administrator"),
    ):
        if db.query(Role).filter(Role.name == role_name).first() is None:
            db.add(Role(name=role_name, description=desc))
    db.commit()


def main() -> None:
    settings = get_settings()
    with SessionLocal() as db:
        ensure_roles(db)
        cat_count = import_catalogue_from_csv(db, settings.catalogue_manifest_path)
        buyer_count = import_simulated_buyers(db, settings.buyer_directory_dir)
        print(f"Seeded roles, {cat_count} catalogue items, and {buyer_count} simulated buyers.")


if __name__ == "__main__":
    main()
