"""Application configuration loaded securely from the root .env file."""

from __future__ import annotations

import hashlib
import socket
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
ROOT_ENV_FILE = PROJECT_ROOT / ".env"

if ROOT_ENV_FILE.exists():
    load_dotenv(ROOT_ENV_FILE, override=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "WeaveID Backend API"
    app_version: str = "0.1.0"
    app_env: str = "development"

    database_url: str = Field(
        default=f"sqlite:///{(BACKEND_DIR / 'weaveid.db').as_posix()}"
    )

    jwt_secret_key: str = Field(default="dev-only-insecure-fallback-change-me")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    lyzr_api_key: str = ""
    lyzr_core_agent_id: str = "6b10f5b24ff17e921e241164"
    lyzr_chat_endpoint: str = "https://agent-prod.studio.lyzr.ai/v3/inference/chat/"
    lyzr_timeout_seconds: float = 60.0

    lyzr_voice_agent_id: str = "6b10fdf36793953bba764c57"
    lyzr_voice_start_endpoint: str = "https://voice-livekit.studio.lyzr.ai/v1/sessions/start"
    lyzr_voice_end_endpoint: str = "https://voice-livekit.studio.lyzr.ai/v1/sessions/end"
    voice_max_session_seconds: int = 300

    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8000,http://127.0.0.1:8000,"
        "http://127.0.0.1:8765,"
        "https://weave-id.vercel.app"
    )
    max_request_body_bytes: int = 6 * 1024 * 1024  # 6 MB
    max_image_upload_bytes: int = 5 * 1024 * 1024  # 5 MB
    ai_rate_limit_per_minute: int = 20
    default_commission_bps: int = 500  # 5.00% configurable demonstration commission
    approval_expiry_hours: int = 24
    weaveid_instance_id: str = ""

    @property
    def resolved_instance_id(self) -> str:
        if self.weaveid_instance_id.strip():
            return self.weaveid_instance_id.strip()[:12]
        raw = f"{socket.gethostname()}:{PROJECT_ROOT.as_posix()}".encode("utf-8", errors="ignore")
        return hashlib.sha256(raw).hexdigest()[:6]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def assets_dir(self) -> Path:
        return PROJECT_ROOT / "assets"

    @property
    def clothing_assets_dir(self) -> Path:
        return self.assets_dir / "clothing"

    @property
    def catalogue_manifest_path(self) -> Path:
        return self.assets_dir / "catalogue_manifest.csv"

    @property
    def buyer_directory_dir(self) -> Path:
        return PROJECT_ROOT / "knowledge_base" / "WeaveID_Buyer_Directory"

    @property
    def storage_dir(self) -> Path:
        return BACKEND_DIR / "storage"

    @property
    def product_images_dir(self) -> Path:
        return self.storage_dir / "product_images"

    @property
    def fingerprints_dir(self) -> Path:
        return self.storage_dir / "fingerprints"

    @property
    def verification_images_dir(self) -> Path:
        return self.storage_dir / "verification_images"

    @property
    def escrow_evidence_dir(self) -> Path:
        return self.storage_dir / "escrow_evidence"

    @property
    def faiss_index_dir(self) -> Path:
        return self.storage_dir / "faiss_index"


@lru_cache
def get_settings() -> Settings:
    return Settings()
