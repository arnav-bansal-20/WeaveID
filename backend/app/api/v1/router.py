from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1 import (
    admin,
    agent,
    auth,
    commissions,
    fingerprints,
    images,
    listings,
    negotiations,
    weavers,
    webhooks,
)
from app.core.rate_limit import default_limit

api_router = APIRouter(prefix="/api/v1", dependencies=[Depends(default_limit())])

api_router.include_router(auth.router)
api_router.include_router(weavers.router)
api_router.include_router(images.router)
api_router.include_router(listings.router)
api_router.include_router(fingerprints.router)
api_router.include_router(negotiations.router)
api_router.include_router(commissions.router)
api_router.include_router(agent.router)
api_router.include_router(webhooks.router)
api_router.include_router(admin.router)
