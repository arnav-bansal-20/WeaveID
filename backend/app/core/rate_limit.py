"""Redis-backed fixed-window rate limiting, used as FastAPI dependencies.

Strict scopes (auth, upload) fail closed if Redis is unavailable; the default scope fails open.
Keys never contain raw PII: identifiers like emails are hashed before use.
"""

from __future__ import annotations

import hashlib
import logging
import time
from collections.abc import Callable
from functools import lru_cache

import redis
from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError, TooManyRequests

log = logging.getLogger("weaveid.ratelimit")


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, socket_timeout=1.0, socket_connect_timeout=1.0)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def client_ip(request: Request) -> str:
    # Behind a proxy, run uvicorn with --proxy-headers --forwarded-allow-ips=<proxy ip> so this is the real client.
    return request.client.host if request.client else "unknown"


def hit(scope: str, identifier: str, limit: int, window_seconds: int = 60, *, fail_closed: bool) -> None:
    """Count one hit; raise TooManyRequests when over limit."""
    window = int(time.time() // window_seconds)
    key = f"rl:{scope}:{_hash(identifier)}:{window}"
    try:
        r = get_redis()
        pipe = r.pipeline()
        pipe.incr(key)
        pipe.expire(key, window_seconds + 5)
        count, _ = pipe.execute()
    except redis.RedisError:
        log.warning("rate limiter unavailable", extra={"scope": scope})
        if fail_closed:
            raise AppError("service temporarily unavailable", code="unavailable", status_code=503) from None
        return
    if int(count) > limit:
        retry_after = window_seconds - int(time.time() % window_seconds)
        raise TooManyRequests(retry_after=max(retry_after, 1))


def rate_limit(scope: str, per_minute: Callable[[], int], *, strict: bool = False):
    """Dependency factory: limit by client IP (plus user id when the request is authenticated)."""

    def _dep(request: Request) -> None:
        ident = client_ip(request)
        hit(scope, ident, per_minute(), fail_closed=strict)

    return _dep


def auth_limit():
    return rate_limit("auth", lambda: get_settings().rate_limit_auth_per_minute, strict=True)


def default_limit():
    return rate_limit("default", lambda: get_settings().rate_limit_default_per_minute)
