"""Async HTTPX clients for the deployed WeaveID Lyzr Core Agent and LiveKit Voice Agent."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.config import Settings

logger = logging.getLogger("weaveid.lyzr")


def _extract_agent_reply(payload: Any) -> str:
    if isinstance(payload, str):
        return payload.strip()
    if isinstance(payload, dict):
        for key in ("response", "agent_response", "message", "output", "text", "reply"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        nested = payload.get("data")
        if isinstance(nested, dict):
            return _extract_agent_reply(nested)
    return ""


def _map_upstream_error(status_code: int, body_text: str) -> HTTPException:
    lower = body_text.lower()
    if status_code in (401, 403):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Lyzr API authentication failed",
        )
    if status_code == 402 or any(tok in lower for tok in ("insufficient credit", "out of credits", "quota exceeded")):
        return HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Insufficient Lyzr credits",
        )
    if status_code == 429:
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Lyzr rate limit reached; please retry shortly",
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Lyzr upstream error (HTTP {status_code})",
    )


class LyzrClient:
    """Server-side Lyzr API gateway. Never logs API keys or LiveKit access tokens."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _require_api_key(self) -> str:
        key = self.settings.lyzr_api_key.strip()
        if not key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="LYZR_API_KEY is not configured on the server",
            )
        return key

    async def send_chat(
        self,
        *,
        user_identity: str,
        session_id: str,
        message: str,
    ) -> dict[str, Any]:
        api_key = self._require_api_key()
        headers = {
            "x-api-key": api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "user_id": user_identity,
            "agent_id": self.settings.lyzr_core_agent_id,
            "session_id": session_id,
            "message": message,
        }
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.settings.lyzr_timeout_seconds) as client:
                resp = await client.post(self.settings.lyzr_chat_endpoint, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="Lyzr Core Agent timed out") from exc
        except httpx.RequestError as exc:
            logger.warning("Lyzr Core Agent network error: %s", type(exc).__name__)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to reach Lyzr Core Agent") from exc

        latency_ms = int((time.perf_counter() - t0) * 1000)
        if resp.status_code != 200:
            raise _map_upstream_error(resp.status_code, resp.text or "")

        try:
            data = resp.json()
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Invalid JSON from Lyzr Core Agent") from exc

        reply = _extract_agent_reply(data)
        if not reply:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Empty reply from Lyzr Core Agent")

        return {
            "reply": reply,
            "http_status": resp.status_code,
            "latency_ms": latency_ms,
        }

    async def start_voice_session(self, *, user_identity: str, room_name: str) -> dict[str, Any]:
        api_key = self._require_api_key()
        headers = {
            "x-api-key": api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "agentId": self.settings.lyzr_voice_agent_id,
            "userIdentity": user_identity,
            "roomName": room_name,
        }
        try:
            async with httpx.AsyncClient(timeout=self.settings.lyzr_timeout_seconds) as client:
                resp = await client.post(self.settings.lyzr_voice_start_endpoint, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="Lyzr Voice API timed out") from exc
        except httpx.RequestError as exc:
            logger.warning("Lyzr Voice API network error: %s", type(exc).__name__)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to reach Lyzr Voice API") from exc

        if resp.status_code not in (200, 201):
            raise _map_upstream_error(resp.status_code, resp.text or "")

        try:
            data = resp.json()
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Invalid JSON from Lyzr Voice API") from exc

        livekit_url = str(data.get("livekitUrl") or "").strip()
        user_token = str(data.get("userToken") or data.get("token") or "").strip()
        actual_room = str(data.get("roomName") or room_name).strip()
        if not livekit_url or not user_token:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Lyzr Voice API response missing livekitUrl or userToken",
            )
        return {
            "livekit_url": livekit_url,
            "token": user_token,
            "room_name": actual_room,
            "agent_dispatched": bool(data.get("agentDispatched", False)),
        }

    async def end_voice_session(self, *, room_name: str) -> int:
        api_key = self._require_api_key()
        headers = {
            "x-api-key": api_key,
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self.settings.lyzr_timeout_seconds) as client:
                resp = await client.post(
                    self.settings.lyzr_voice_end_endpoint,
                    headers=headers,
                    json={"roomName": room_name},
                )
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="Lyzr Voice end timed out") from exc
        except httpx.RequestError as exc:
            logger.warning("Lyzr Voice end network error: %s", type(exc).__name__)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to end Lyzr Voice session") from exc

        if resp.status_code not in (200, 201, 204):
            raise _map_upstream_error(resp.status_code, resp.text or "")
        return resp.status_code
