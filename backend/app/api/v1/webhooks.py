from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, Request

from app.api.deps import DbSession, PaymentsDep
from app.services.escrow import service as escrow_svc

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/payments")
async def payment_webhook(
    request: Request,
    db: DbSession,
    provider: PaymentsDep,
    signature: Annotated[str | None, Header(alias="X-WeaveID-Signature")] = None,
) -> dict[str, str]:
    raw_body = await request.body()
    event = provider.verify_webhook(raw_body, signature)
    c = escrow_svc.handle_payment_webhook(db, event=event)
    return {"status": "ok", "commission_state": c.state}
