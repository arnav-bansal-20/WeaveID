"""FastAPI dependencies: DB session, current user, RBAC, rate limits, service singletons."""

from __future__ import annotations

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Forbidden, Unauthorized
from app.core.rate_limit import client_ip, hit
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.services.ml import LoomClassifier, PatchEmbedder, get_classifier, get_embedder
from app.services.payments import PaymentProvider, get_payment_provider
from app.services.storage import ObjectStorage, get_storage

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def _authenticate(
    db: Session,
    creds: HTTPAuthorizationCredentials | None,
) -> tuple[User, str] | None:
    if creds is None:
        return None
    if creds.scheme.lower() != "bearer":
        raise Unauthorized("unsupported authorization scheme")
    try:
        payload = decode_access_token(creds.credentials)
        uid = uuid.UUID(str(payload["sub"]))
        scope = str(payload.get("scope", "full"))
    except (jwt.PyJWTError, ValueError, KeyError):
        raise Unauthorized("invalid or expired access token") from None

    user = db.get(User, uid)
    if not user or not user.is_active:
        raise Unauthorized("user not found or inactive")
    return user, scope


def get_optional_user(
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User | None:
    res = _authenticate(db, creds)
    if res is None:
        return None
    user, scope = res
    if scope != "full":
        raise Forbidden("agent-scoped token is restricted to proposal endpoints")
    return user


def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise Unauthorized("authentication required")
    return user


def get_weaver_or_agent(
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    res = _authenticate(db, creds)
    if res is None:
        raise Unauthorized("authentication required")
    user, scope = res
    if user.role != Role.WEAVER.value or scope not in ("full", "agent_propose"):
        raise Forbidden("insufficient role privileges")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
WeaverOrAgentUser = Annotated[User, Depends(get_weaver_or_agent)]


def require_roles(*roles: Role):
    allowed = {r.value for r in roles}

    def _check(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise Forbidden("insufficient role privileges")
        return user

    return _check


WeaverUser = Annotated[User, Depends(require_roles(Role.WEAVER))]
BuyerUser = Annotated[User, Depends(require_roles(Role.BUYER))]
AdminUser = Annotated[User, Depends(require_roles(Role.ADMIN))]


def upload_rate_limit(request: Request, user: CurrentUser) -> None:
    limit = get_settings().rate_limit_upload_per_minute
    hit("upload", f"{user.id}:{client_ip(request)}", limit, fail_closed=True)


IdempotencyHeader = Annotated[str | None, Header(alias="Idempotency-Key")]
StorageDep = Annotated[ObjectStorage, Depends(get_storage)]
ClassifierDep = Annotated[LoomClassifier, Depends(get_classifier)]
EmbedderDep = Annotated[PatchEmbedder, Depends(get_embedder)]
PaymentsDep = Annotated[PaymentProvider, Depends(get_payment_provider)]
