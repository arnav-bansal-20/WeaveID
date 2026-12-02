from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import CurrentUser, DbSession, WeaverUser
from app.core.rate_limit import auth_limit
from app.core.security import create_access_token
from app.models.enums import Role
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.schemas.common import ORMResponse
from app.services import auth as auth_svc
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["auth"])


class AgentTokenOut(ORMResponse):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    scope: str = "agent_propose"


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_limit())],
)
def register(body: RegisterRequest, db: DbSession) -> UserOut:
    user = auth_svc.register_user(
        db,
        email=body.email,
        password=body.password,
        role=Role(body.role),
        display_name=body.display_name,
    )
    return UserOut.model_validate(user)


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(auth_limit())])
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    _, access, ttl, refresh = auth_svc.login(db, email=body.email, password=body.password)
    return TokenResponse(access_token=access, expires_in=ttl, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(auth_limit())])
def refresh(body: RefreshRequest, db: DbSession) -> TokenResponse:
    access, ttl, new_refresh = auth_svc.rotate_refresh_token(db, raw_token=body.refresh_token)
    return TokenResponse(access_token=access, expires_in=ttl, refresh_token=new_refresh)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: LogoutRequest, user: CurrentUser, db: DbSession) -> Response:
    auth_svc.logout(db, user=user, raw_refresh_token=body.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/agent-token", response_model=AgentTokenOut)
def mint_agent_token(weaver: WeaverUser, db: DbSession) -> AgentTokenOut:
    """Issues a 15-min token locked to this weaver that may ONLY propose actions — never approve/publish/order."""
    token, ttl = create_access_token(weaver.id, weaver.role, scope="agent_propose")
    record_audit(db, actor=weaver, action="auth.mint_agent_token", entity_type="user", entity_id=weaver.id)
    db.commit()
    return AgentTokenOut(access_token=token, expires_in=ttl)
