"""WeaveID FastAPI application factory and static route mounts."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.routers import (
    approvals,
    artisans,
    auth,
    buyers,
    catalogue,
    chat,
    delivery,
    disputes,
    escrow,
    fingerprints,
    health,
    matches,
    negotiations,
    notifications,
    orders,
    outreach,
    pricing,
    products,
    voice,
)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    if settings.app_env.lower() == "production" and settings.jwt_secret_key == "dev-only-insecure-fallback-change-me":
        raise RuntimeError("Insecure default JWT_SECRET_KEY is forbidden in production environment")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "WeaveID Complete Backend API (Phases 1-5) — Auth, Catalogue, Artisan & Buyer Profiles, "
            "Products & Inventory, Hybrid Fabric Fingerprinting, Matching, Negotiation, Approvals, "
            "Orders, Simulated Milestone Escrow, Append-Only Ledger, Disputes & Lyzr AI."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def limit_request_body_size(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > settings.max_request_body_bytes:
                    return JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content={"detail": "Request payload exceeds allowed size limit"},
                    )
            except ValueError:
                pass
        return await call_next(request)

    if settings.clothing_assets_dir.exists():
        app.mount(
            "/assets/clothing",
            StaticFiles(directory=str(settings.clothing_assets_dir)),
            name="clothing_assets",
        )

    settings.product_images_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/storage/product_images",
        StaticFiles(directory=str(settings.product_images_dir)),
        name="product_images",
    )

    settings.verification_images_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/storage/verification_images",
        StaticFiles(directory=str(settings.verification_images_dir)),
        name="verification_images",
    )

    demo_html = Path(__file__).resolve().parent / "static" / "fingerprint_demo.html"
    business_demo_html = Path(__file__).resolve().parent / "static" / "business_demo.html"
    escrow_demo_html = Path(__file__).resolve().parent / "static" / "escrow_demo.html"

    @app.get("/fingerprint-demo", include_in_schema=False)
    def fingerprint_demo_page():
        return FileResponse(demo_html)

    @app.get("/business-demo", include_in_schema=False)
    def business_demo_page():
        return FileResponse(business_demo_html)

    @app.get("/escrow-demo", include_in_schema=False)
    def escrow_demo_page():
        return FileResponse(escrow_demo_html)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(catalogue.router)
    app.include_router(artisans.router)
    app.include_router(products.router)
    app.include_router(chat.router)
    app.include_router(voice.router)
    app.include_router(buyers.router)
    app.include_router(fingerprints.router)
    app.include_router(pricing.router)
    app.include_router(matches.router)
    app.include_router(negotiations.router)
    app.include_router(approvals.router)
    app.include_router(outreach.router)
    app.include_router(orders.router)
    app.include_router(escrow.router)
    app.include_router(delivery.router)
    app.include_router(disputes.router)
    app.include_router(notifications.router)

    frontend_dist_dir = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_production_frontend(full_path: str):
        clean_path = full_path.lstrip("/")
        if clean_path == "api" or clean_path.startswith(("api/", "storage/")):
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})

        if (frontend_dist_dir / "index.html").is_file():
            if clean_path:
                candidate = (frontend_dist_dir / clean_path).resolve()
                try:
                    candidate.relative_to(frontend_dist_dir)
                    if candidate.is_file():
                        return FileResponse(candidate)
                except ValueError:
                    pass
            return FileResponse(frontend_dist_dir / "index.html")

        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": "Frontend production bundle not built; run npm --prefix frontend run build or use Vite on :5173"},
        )

    return app


app = create_app()
