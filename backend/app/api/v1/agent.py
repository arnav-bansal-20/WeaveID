from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import DbSession, WeaverOrAgentUser, WeaverUser
from app.models.agent_action import AgentAction
from app.schemas.agent import (
    AgentActionOut,
    AgentDecisionRequest,
    ProposeCounterRequest,
    ProposeListingRequest,
    ProposeOutreachRequest,
    ProposePriceRequest,
)
from app.services import agent as agent_svc

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/actions", response_model=list[AgentActionOut])
def list_my_actions(weaver: WeaverOrAgentUser, db: DbSession) -> list[AgentActionOut]:
    rows = db.scalars(
        select(AgentAction).where(AgentAction.weaver_id == weaver.id).order_by(AgentAction.created_at.desc())
    ).all()
    return [AgentActionOut.model_validate(r) for r in rows]


@router.post("/propose/listing", response_model=AgentActionOut, status_code=status.HTTP_201_CREATED)
def propose_listing(body: ProposeListingRequest, weaver: WeaverOrAgentUser, db: DbSession) -> AgentActionOut:
    act = agent_svc.propose_listing_draft(db, weaver=weaver, **body.model_dump())
    return AgentActionOut.model_validate(act)


@router.post("/propose/price", response_model=AgentActionOut, status_code=status.HTTP_201_CREATED)
def propose_price(body: ProposePriceRequest, weaver: WeaverOrAgentUser, db: DbSession) -> AgentActionOut:
    act = agent_svc.propose_price_suggestion(db, weaver=weaver, listing_id=body.listing_id)
    return AgentActionOut.model_validate(act)


@router.post("/propose/outreach", response_model=AgentActionOut, status_code=status.HTTP_201_CREATED)
def propose_outreach(body: ProposeOutreachRequest, weaver: WeaverOrAgentUser, db: DbSession) -> AgentActionOut:
    act = agent_svc.propose_outreach(db, weaver=weaver, listing_id=body.listing_id, buyer_segment=body.buyer_segment)
    return AgentActionOut.model_validate(act)


@router.post("/propose/counter-offer", response_model=AgentActionOut, status_code=status.HTTP_201_CREATED)
def propose_counter(body: ProposeCounterRequest, weaver: WeaverOrAgentUser, db: DbSession) -> AgentActionOut:
    act = agent_svc.propose_counter_offer(db, weaver=weaver, negotiation_id=body.negotiation_id)
    return AgentActionOut.model_validate(act)


@router.post("/actions/{action_id}/decide", response_model=AgentActionOut)
def decide_action(
    action_id: uuid.UUID, body: AgentDecisionRequest, weaver: WeaverUser, db: DbSession
) -> AgentActionOut:
    act = agent_svc.decide_agent_action(db, weaver=weaver, action_id=action_id, approve=body.approve)
    return AgentActionOut.model_validate(act)
