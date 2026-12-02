from __future__ import annotations

import io
import os
from collections.abc import Generator
from pathlib import Path

import fakeredis
import pytest
from fastapi.testclient import TestClient
from PIL import Image as PilImage
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

# Configure required environment variables BEFORE importing app modules.
os.environ.setdefault("WEAVEID_ENV", "test")
os.environ.setdefault("WEAVEID_DATABASE_URL", "sqlite:///./unused_default.db")
os.environ.setdefault("WEAVEID_JWT_SECRET", "test-jwt-secret-key-at-least-32-bytes-long-012345")
os.environ.setdefault("WEAVEID_PAYMENT_WEBHOOK_SECRET", "test-webhook-secret-key-at-least-32-bytes-long-99")
os.environ.setdefault("WEAVEID_S3_ACCESS_KEY", "test-access-key")
os.environ.setdefault("WEAVEID_S3_SECRET_KEY", "test-secret-key")
os.environ.setdefault("WEAVEID_CORS_ORIGINS", "http://localhost:3000")

import app.models  # noqa: E402,F401
from app.core import config as config_mod  # noqa: E402
from app.core import rate_limit as rl_mod  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import build_engine, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.enums import Role  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.ml import get_classifier, get_embedder  # noqa: E402
from app.services.payments import get_payment_provider  # noqa: E402
from app.services.storage import InMemoryStorage, get_storage  # noqa: E402


@pytest.fixture()
def fake_redis(monkeypatch: pytest.MonkeyPatch):
    r = fakeredis.FakeRedis()
    monkeypatch.setattr(rl_mod, "get_redis", lambda: r)
    return r


@pytest.fixture()
def mem_storage() -> InMemoryStorage:
    return InMemoryStorage()


@pytest.fixture()
def db_session_factory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ext_url = os.environ.get("WEAVEID_TEST_DATABASE_URL")
    db_url = ext_url if ext_url else f"sqlite:///{tmp_path / 'weaveid_test.db'}"
    monkeypatch.setenv("WEAVEID_DATABASE_URL", db_url)
    config_mod.get_settings.cache_clear()

    engine = build_engine(db_url)
    if db_url.startswith("postgresql"):
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    yield factory
    engine.dispose()


@pytest.fixture()
def db(db_session_factory) -> Generator[Session, None, None]:
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session_factory, fake_redis, mem_storage: InMemoryStorage) -> Generator[TestClient, None, None]:
    config_mod.get_settings.cache_clear()
    get_classifier.cache_clear()
    get_embedder.cache_clear()
    get_payment_provider.cache_clear()

    app = create_app()

    def _override_db():
        s = db_session_factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_storage] = lambda: mem_storage

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def make_image_bytes(
    fmt: str = "JPEG",
    size: tuple[int, int] = (128, 128),
    color: tuple[int, int, int] = (180, 40, 60),
    checker: bool = False,
    with_exif_gps: bool = False,
) -> bytes:
    im = PilImage.new("RGB", size, color)
    if checker:
        px = im.load()
        assert px is not None
        for x in range(size[0]):
            for y in range(size[1]):
                if ((x // 8) + (y // 8)) % 2 == 0:
                    px[x, y] = (20, 200, 220)
    buf = io.BytesIO()
    if with_exif_gps and fmt == "JPEG":
        exif = PilImage.Exif()
        exif[0x010F] = "CameraMaker"  # Make
        exif[0x0110] = "PhoneModel"   # Model
        # 0x8825 = GPSInfo IFD
        exif[0x8825] = {1: "N", 2: (25.0, 19.0, 0.0), 3: "E", 4: (82.0, 59.0, 0.0)}
        im.save(buf, format=fmt, exif=exif.tobytes())
    else:
        im.save(buf, format=fmt)
    return buf.getvalue()


def register_and_login(client: TestClient, email: str, role: str, password: str = "StrongPass123!") -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "role": role, "display_name": email.split("@")[0]},
    )
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    tok = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert tok.status_code == 200, tok.text
    data = tok.json()
    return {
        "id": uid,
        "access": data["access_token"],
        "refresh": data["refresh_token"],
    }


def create_admin(db: Session, client: TestClient, email: str = "admin@test.example") -> dict[str, str]:
    pw = "AdminPass1234!"
    u = User(email=email, password_hash=hash_password(pw), role=Role.ADMIN.value, display_name="Admin")
    db.add(u)
    db.commit()
    tok = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert tok.status_code == 200, tok.text
    return {"id": str(u.id), "access": tok.json()["access_token"], "refresh": tok.json()["refresh_token"]}


def auth_headers(token: str, idem: str | None = None) -> dict[str, str]:
    h = {"Authorization": f"Bearer {token}"}
    if idem:
        h["Idempotency-Key"] = idem
    return h
