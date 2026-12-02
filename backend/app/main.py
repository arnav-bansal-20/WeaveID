"""WeaveID FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.models  # noqa: F401  ensure SQLAlchemy models are registered
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import BodySizeLimitMiddleware, RequestContextMiddleware, SecurityHeadersMiddleware


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level)

    # Interactive docs are disabled in production to reduce reconnaissance surface.
    app = FastAPI(
        title="WeaveID API",
        version="0.1.0",
        docs_url=None if s.is_prod else "/docs",
        redoc_url=None if s.is_prod else "/redoc",
        openapi_url=None if s.is_prod else "/openapi.json",
    )

    install_error_handlers(app)

    if s.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=s.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
            max_age=600,
        )

    app.add_middleware(BodySizeLimitMiddleware, max_bytes=s.max_request_bytes)
    app.add_middleware(SecurityHeadersMiddleware, hsts=s.is_prod)
    app.add_middleware(RequestContextMiddleware)

    @app.get("/healthz", tags=["meta"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(api_router)
    return app


_app: FastAPI | None = None


def __getattr__(name: str) -> FastAPI:
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(name)
