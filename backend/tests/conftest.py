"""Pytest fixtures using an isolated temporary SQLite database and temporary storage."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: F401, E402
from app.config import Settings  # noqa: E402
from app.database import Base, create_app_engine, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.user import Role  # noqa: E402
from app.routers.chat import get_lyzr_client  # noqa: E402
from app.routers.voice import get_voice_lyzr_client  # noqa: E402
from app.services.buyer_importer import import_simulated_buyers  # noqa: E402
from app.services.catalogue_importer import import_catalogue_from_csv  # noqa: E402


class MockLyzrClient:
    """Mocked Lyzr gateway used ONLY during automated unit tests to conserve credits."""

    async def send_chat(self, *, user_identity: str, session_id: str, message: str):
        return {
            "reply": f"[TEST_MOCK] Received for {user_identity} ({session_id}): {message}",
            "http_status": 200,
            "latency_ms": 12,
        }

    async def start_voice_session(self, *, user_identity: str, room_name: str):
        return {
            "livekit_url": "wss://mock.livekit.local",
            "token": "mock-short-lived-jwt-token",
            "room_name": room_name,
            "agent_dispatched": True,
        }

    async def end_voice_session(self, *, room_name: str) -> int:
        return 204


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_weaveid.db"
    storage_dir = tmp_path / "storage"
    (storage_dir / "product_images").mkdir(parents=True, exist_ok=True)
    return Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key="pytest-only-secret-key-at-least-32-bytes-long",
        jwt_access_token_expire_minutes=30,
        lyzr_api_key="pytest-mock-key",
    )


@pytest.fixture()
def test_db_and_client(test_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_app_engine(test_settings.database_url)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    # Override storage_dir property on test_settings via monkeypatch on Settings.product_images_dir
    prod_img_dir = tmp_path / "storage" / "product_images"
    prod_img_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Settings, "product_images_dir", property(lambda self: prod_img_dir))

    with TestingSession() as db:
        for role_name in ("artisan", "buyer", "admin"):
            db.add(Role(name=role_name, description=role_name))
        db.commit()
        import_catalogue_from_csv(db, test_settings.catalogue_manifest_path)
        import_simulated_buyers(db, test_settings.buyer_directory_dir)

    app = create_app(test_settings)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    mock_lyzr = MockLyzrClient()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_lyzr_client] = lambda: mock_lyzr
    app.dependency_overrides[get_voice_lyzr_client] = lambda: mock_lyzr

    with TestClient(app) as client:
        yield client, TestingSession, test_settings

    engine.dispose()
