"""Application settings. Every value comes from environment variables (prefix WEAVEID_).

Secrets have no defaults: the app refuses to start if they are missing or weak.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

EMBEDDING_DIM = 512  # Changing this requires a new Alembic migration.


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WEAVEID_", extra="ignore", case_sensitive=False)

    env: Literal["dev", "test", "prod"] = "dev"
    log_level: str = "INFO"

    # --- Infrastructure ---
    database_url: str
    redis_url: str = "redis://localhost:6379/0"

    # --- Auth ---
    jwt_secret: SecretStr
    jwt_issuer: str = "weaveid"
    jwt_audience: str = "weaveid-api"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=90)
    login_max_failures: int = Field(default=5, ge=1)
    login_lockout_base_seconds: int = Field(default=60, ge=1)
    login_lockout_max_seconds: int = Field(default=3600, ge=1)

    # --- HTTP hardening ---
    cors_origins: str = ""  # comma-separated allowlist, e.g. "https://app.weaveid.in"
    max_request_bytes: int = Field(default=12 * 1024 * 1024, ge=1024)
    trust_proxy_headers: bool = False

    # --- Rate limits (requests per minute) ---
    rate_limit_auth_per_minute: int = Field(default=10, ge=1)
    rate_limit_upload_per_minute: int = Field(default=20, ge=1)
    rate_limit_default_per_minute: int = Field(default=120, ge=1)

    # --- Object storage ---
    s3_endpoint_url: str | None = None
    s3_public_endpoint_url: str | None = None  # endpoint used inside presigned URLs
    s3_region: str = "us-east-1"
    s3_access_key: SecretStr
    s3_secret_key: SecretStr
    s3_bucket: str = "weaveid-private"
    presign_ttl_seconds: int = Field(default=300, ge=30, le=3600)

    # --- Images ---
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    max_image_pixels: int = Field(default=40_000_000, ge=10_000)
    min_image_side: int = Field(default=64, ge=1)

    # --- ML / fingerprint ---
    ml_backend: Literal["stub"] = "stub"
    fingerprint_similarity_threshold: float = Field(default=0.90, gt=0.0, le=1.0)
    classifier_handloom_threshold: float = Field(default=0.80, gt=0.0, le=1.0)
    ml_stub_classifier_label: Literal["handloom", "powerloom"] = "handloom"
    ml_stub_classifier_score: float = Field(default=0.95, ge=0.0, le=1.0)

    # --- Escrow / payments ---
    yarn_tranche_bps: int = Field(default=3000, ge=0, le=10000)
    payment_provider: Literal["mock"] = "mock"
    payment_webhook_secret: SecretStr
    payment_webhook_tolerance_seconds: int = Field(default=300, ge=30)
    mock_payment_auto_capture: bool = True
    idempotency_ttl_hours: int = Field(default=24, ge=1)

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, v: str) -> str:
        if v.startswith("postgres://"):
            return "postgresql+psycopg://" + v[len("postgres://") :]
        if v.startswith("postgresql://"):
            return "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    @field_validator("jwt_secret", "payment_webhook_secret")
    @classmethod
    def _strong_secret(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("must be at least 32 characters")
        return v

    @model_validator(mode="after")
    def _check_cors(self) -> Settings:
        for origin in self.cors_origin_list:
            if origin == "*" or not origin.startswith(("http://", "https://")):
                raise ValueError(f"invalid CORS origin {origin!r}; wildcard is not allowed")
            if self.env == "prod" and origin.startswith("http://"):
                raise ValueError("CORS origins must use https in prod")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
