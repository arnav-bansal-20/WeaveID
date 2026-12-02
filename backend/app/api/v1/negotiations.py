from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_, select

from app.api.deps import BuyerUser, CurrentUser, DbSession, WeaverUser
from app.models.enums import Role
from app.models.negotiation import Negotiation
from app.schemas.commission import CommissionOut
from app.schemas.common import ORMResponse
from app.schemas.negotiation import CounterOfferRequest, NegotiationOut, NegotiationStartRequest
from app.services import negotiation as neg_svc

router = APIRouter(prefix="/negotiations", tags=["negotiations"])


class AcceptNegotiationOut(ORMResponse):
    negotiation: NegotiationOut
    commission: CommissionOut


@router.get("", response_model=list[NegotiationOut])
def list_my_negotiations(user: CurrentUser, db: DbSession) -> list[NegotiationOut]:
    stmt = select(Negotiation).order_by(Negotiation.updated_at.desc())
    if user.role != Role.ADMIN.value:
        stmt = stmt.where(or_(Negotiation.buyer_id == user.id, Negotiation.weaver_id == user.id))
    rows = db.scalars(stmt).all()
    return [NegotiationOut.model_validate(r) for r in rows]


@router.post("", response_model=NegotiationOut, status_code=status.HTTP_201_CREATED)
def start_negotiation(body: NegotiationStartRequest, buyer: BuyerUser, db: DbSession) -> NegotiationOut:
    neg = neg_svc.start_negotiation(
        db,
        buyer=buyer,
        listing_id=body.listing_id,
        initial_offer_paise=body.offer_paise,
        message=body.message,
    )
    return NegotiationOut.model_validate(neg)


@router.get("/{negotiation_id}", response_model=NegotiationOut)
def get_negotiation(negotiation_id: uuid.UUID, user: CurrentUser, db: DbSession) -> NegotiationOut:
    neg = neg_svc.get_negotiation_for_party(db, negotiation_id, user)
    return NegotiationOut.model_validate(neg)


@router.post("/{negotiation_id}/offers", response_model=NegotiationOut, status_code=status.HTTP_201_CREATED)
def post_counter_offer(
    negotiation_id: uuid.UUID, body: CounterOfferRequest, user: CurrentUser, db: DbSession
) -> NegotiationOut:
    neg_svc.add_counter_offer(
        db, actor=user, negotiation_id=negotiation_id, amount_paise=body.amount_paise, message=body.message
    )
    neg = neg_svc.get_negotiation_for_party(db, negotiation_id, user)
    return NegotiationOut.model_validate(neg)


@router.post("/{negotiation_id}/accept", response_model=AcceptNegotiationOut)
def accept_negotiation(negotiation_id: uuid.UUID, weaver: WeaverUser, db: DbSession) -> AcceptNegotiationOut:
    neg, commission = neg_svc.weaver_accept_negotiation(db, weaver=weaver, negotiation_id=negotiation_id)
    return AcceptNegotiationOut(
        negotiation=NegotiationOut.model_validate(neg),
        commission=CommissionOut.model_validate(commission),
    )


@router.post("/{negotiation_id}/reject", response_model=NegotiationOut)
def reject_negotiation(negotiation_id: uuid.UUID, user: CurrentUser, db: DbSession) -> NegotiationOut:
    neg = neg_svc.reject_negotiation(db, actor=user, negotiation_id=negotiation_id)
    return NegotiationOut.model_validate(neg)
