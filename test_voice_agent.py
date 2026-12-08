"""Isolated test and minimal local WebRTC bridge for the WeaveID Lyzr Voice Agent."""

from __future__ import annotations

import argparse
import http.server
import json
import os
import secrets
import signal
import sys
import time
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

DEFAULT_VOICE_AGENT_ID = "6b10fdf36793953bba764c57"
DEFAULT_START_ENDPOINT = "https://voice-livekit.studio.lyzr.ai/v1/sessions/start"
DEFAULT_END_ENDPOINT = "https://voice-livekit.studio.lyzr.ai/v1/sessions/end"
DEFAULT_USER_IDENTITY = "weaveid_voice_test_user"
REQUEST_TIMEOUT_SECONDS = 30

SENSITIVE_KEY_TOKENS = ("token", "key", "secret", "password", "auth", "jwt")


def load_config() -> dict[str, str]:
    """Load required voice configuration from .env without modifying or exposing secrets."""
    load_dotenv(override=False)
    return {
        "api_key": os.getenv("LYZR_API_KEY", "").strip(),
        "agent_id": os.getenv("LYZR_VOICE_AGENT_ID", DEFAULT_VOICE_AGENT_ID).strip() or DEFAULT_VOICE_AGENT_ID,
        "start_endpoint": os.getenv("LYZR_VOICE_START_ENDPOINT", DEFAULT_START_ENDPOINT).strip()
        or DEFAULT_START_ENDPOINT,
        "end_endpoint": os.getenv("LYZR_VOICE_END_ENDPOINT", DEFAULT_END_ENDPOINT).strip()
        or DEFAULT_END_ENDPOINT,
    }


def make_unique_room_name() -> str:
    """Generate a unique LiveKit room name per session."""
    return f"weaveid-voice-test-{int(time.time())}-{secrets.token_hex(3)}"


def redact_sensitive(obj: Any, parent_key: str = "") -> Any:
    """Return a copy of JSON data with tokens/keys/JWTs masked for safe logging."""
    if isinstance(obj, dict):
        return {k: redact_sensitive(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_sensitive(item, parent_key) for item in obj]
    if isinstance(obj, str):
        key_lower = parent_key.lower()
        is_jwt = obj.count(".") == 2 and len(obj) > 40
        if any(tok in key_lower for tok in SENSITIVE_KEY_TOKENS) or is_jwt:
            return f"[REDACTED len={len(obj)}]"
    return obj


def classify_http_error(status: int, body_text: str) -> str:
    """Categorize HTTP failures clearly."""
    lower = body_text.lower()
    if status in (401, 403):
        return "Authentication error (invalid or unauthorized x-api-key)"
    if status == 402 or any(tok in lower for tok in ("credit", "quota", "balance", "insufficient")):
        return "Insufficient Lyzr credits or quota exceeded"
    if status == 429:
        return "Rate limit exceeded (HTTP 429)"
    if status >= 500:
        return f"Server error (HTTP {status})"
    return f"API error (HTTP {status})"


def start_voice_session(cfg: dict[str, str], room_name: str, user_identity: str = DEFAULT_USER_IDENTITY) -> dict[str, Any]:
    """Call Lyzr Voice /v1/sessions/start and return status, timing, and parsed payload."""
    headers = {
        "x-api-key": cfg["api_key"],
        "Content-Type": "application/json",
    }
    payload = {
        "agentId": cfg["agent_id"],
        "userIdentity": user_identity,
        "roomName": room_name,
    }
    t0 = time.perf_counter()
    resp = requests.post(
        cfg["start_endpoint"],
        headers=headers,
        json=payload,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    elapsed = time.perf_counter() - t0
    raw = resp.text or ""
    data: Any = None
    try:
        data = resp.json()
    except ValueError:
        data = None
    return {
        "status_code": resp.status_code,
        "elapsed": elapsed,
        "data": data,
        "raw_text": raw,
    }


def end_voice_session(cfg: dict[str, str], room_name: str) -> dict[str, Any]:
    """Call Lyzr Voice /v1/sessions/end to terminate and clean up a session."""
    headers = {
        "x-api-key": cfg["api_key"],
        "Content-Type": "application/json",
    }
    payload = {"roomName": room_name}
    t0 = time.perf_counter()
    resp = requests.post(
        cfg["end_endpoint"],
        headers=headers,
        json=payload,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    elapsed = time.perf_counter() - t0
    data: Any = None
    try:
        data = resp.json()
    except ValueError:
        data = None
    return {
        "status_code": resp.status_code,
        "elapsed": elapsed,
        "data": data,
        "raw_text": resp.text or "",
    }


def extract_session_fields(data: Any, fallback_room: str) -> dict[str, str]:
    """Inspect known and nested response keys without inventing missing fields."""
    if not isinstance(data, dict):
        return {}
    sources: list[dict[str, Any]] = [data]
    if isinstance(data.get("data"), dict):
        sources.append(data["data"])
    if isinstance(data.get("session"), dict):
        sources.append(data["session"])

    url = ""
    token = ""
    room_name = ""

    for src in sources:
        for k in ("livekitUrl", "livekit_url", "wsUrl", "ws_url", "serverUrl", "server_url", "url"):
            val = src.get(k)
            if isinstance(val, str) and val.strip() and not url:
                url = val.strip()
        for k in (
            "userToken",
            "user_token",
            "token",
            "accessToken",
            "access_token",
            "participantToken",
            "participant_token",
            "livekitToken",
        ):
            val = src.get(k)
            if isinstance(val, str) and val.strip() and not token:
                token = val.strip()
        for k in ("roomName", "room_name", "room"):
            val = src.get(k)
            if isinstance(val, str) and val.strip() and not room_name:
                room_name = val.strip()

    return {
        "livekit_url": url,
        "access_token": token,
        "room_name": room_name or fallback_room,
    }


def run_api_connectivity_test(cfg: dict[str, str]) -> int:
    """Test Voice API auth, session creation, inspect actual response, and terminate cleanly."""
    room_name = make_unique_room_name()
    effective_room = room_name
    start_ok = False
    end_ok = False

    print("WeaveID Lyzr Voice Agent API Connectivity Test")
    print(f"Start Endpoint : {cfg['start_endpoint']}")
    print(f"End Endpoint   : {cfg['end_endpoint']}")
    print(f"Voice Agent ID : {cfg['agent_id']}")
    print("API Key        : [LOADED FROM .env - REDACTED]")
    print(f"Requested Room : {room_name}")

    try:
        try:
            start_res = start_voice_session(cfg, room_name)
        except requests.Timeout:
            print(f"[FAIL] Start session timed out after {REQUEST_TIMEOUT_SECONDS}s")
            return 1
        except requests.RequestException as exc:
            print(f"[FAIL] Start session network error: {type(exc).__name__}")
            return 1

        status = start_res["status_code"]
        print(f"\n--- POST /v1/sessions/start ---")
        print(f"HTTP Status    : {status}")
        print(f"Response Time  : {start_res['elapsed']:.2f}s")

        if status not in (200, 201):
            print(f"Error          : {classify_http_error(status, start_res['raw_text'])}")
            if start_res["raw_text"]:
                print(f"Body           : {start_res['raw_text'][:500]}")
            return 1

        data = start_res["data"]
        if not isinstance(data, dict):
            print("Error          : HTTP 200/201 response was not a JSON object")
            print(f"Raw Body       : {start_res['raw_text'][:400]}")
            return 1

        print("Response Keys  :", list(data.keys()))
        print("Sanitized JSON :", json.dumps(redact_sensitive(data), indent=2, ensure_ascii=False))

        fields = extract_session_fields(data, room_name)
        effective_room = fields.get("room_name") or room_name
        has_url = bool(fields.get("livekit_url"))
        has_token = bool(fields.get("access_token"))
        print(f"Detected URL   : {fields.get('livekit_url') or '(NOT FOUND)'}")
        print(f"Detected Token : {'[PRESENT - REDACTED]' if has_token else '(NOT FOUND)'}")
        print(f"Detected Room  : {effective_room}")
        start_ok = has_url and has_token
    finally:
        # Always attempt session termination if we attempted a session start, to avoid dangling rooms/credits.
        if start_ok or effective_room:
            try:
                end_res = end_voice_session(cfg, effective_room)
                print(f"\n--- POST /v1/sessions/end ---")
                print(f"Room Name      : {effective_room}")
                print(f"HTTP Status    : {end_res['status_code']}")
                print(f"Response Time  : {end_res['elapsed']:.2f}s")
                if end_res["data"] is not None:
                    print("Sanitized JSON :", json.dumps(redact_sensitive(end_res["data"]), indent=2, ensure_ascii=False))
                elif end_res["raw_text"]:
                    print("Raw Body       :", end_res["raw_text"][:300])
                end_ok = end_res["status_code"] in (200, 201, 204)
            except requests.RequestException as exc:
                print(f"\n--- POST /v1/sessions/end ---")
                print(f"End session failed: {type(exc).__name__}")

    print("\n=== Voice API Pre-Flight Summary ===")
    print(f"[{'PASS' if start_ok else 'FAIL'}] Voice API Auth & Session Creation")
    print(f"[{'PASS' if end_ok else 'FAIL'}] Session Termination (/v1/sessions/end)")
    return 0 if (start_ok and end_ok) else 1


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="WeaveID Lyzr Voice Agent isolated test tool.")
    parser.add_argument(
        "--test-api",
        action="store_true",
        help="Run automated Voice API start/inspect/end connectivity test.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the minimal local voice testing web interface.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Local UI bind host (default 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8765, help="Local UI bind port (default 8765).")
    args = parser.parse_args()

    cfg = load_config()
    if not cfg["api_key"]:
        print("ERROR: LYZR_API_KEY is empty or missing in .env.")
        return 2

    if args.serve:
        return run_local_server(cfg, args.host, args.port)
    return run_api_connectivity_test(cfg)


def run_local_server(cfg: dict[str, str], host: str, port: int) -> int:
    """Serve minimal local WebRTC test UI and proxy start/end requests server-side."""
    ui_path = Path(__file__).with_name("voice_test_ui.html")
    if not ui_path.exists():
        print(f"ERROR: Missing UI file {ui_path}")
        return 1

    active_rooms: set[str] = set()

    class VoiceTestHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *msg_args: Any) -> None:
            # Suppress raw request bodies or tokens in logs.
            sys.stdout.write(f"[HTTP] {self.address_string()} - {format % msg_args}\n")
            sys.stdout.flush()

        def _send_json(self, code: int, obj: Any) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                html = ui_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(html)
                return
            if self.path == "/health":
                self._send_json(200, {"status": "ok", "agent_id": cfg["agent_id"]})
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0") or "0")
            body_raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(body_raw.decode("utf-8"))
            except ValueError:
                self._send_json(400, {"error": "Invalid JSON body"})
                return

            if self.path == "/api/voice/start":
                room_name = make_unique_room_name()
                user_id = str(body.get("userIdentity") or DEFAULT_USER_IDENTITY).strip() or DEFAULT_USER_IDENTITY
                try:
                    res = start_voice_session(cfg, room_name, user_identity=user_id)
                except requests.Timeout:
                    self._send_json(504, {"error": "Lyzr start session request timed out"})
                    return
                except requests.RequestException as exc:
                    self._send_json(502, {"error": f"Lyzr network error: {type(exc).__name__}"})
                    return

                if res["status_code"] not in (200, 201) or not isinstance(res["data"], dict):
                    err = classify_http_error(res["status_code"], res["raw_text"])
                    self._send_json(res["status_code"] or 502, {"error": err, "detail": res["raw_text"][:300]})
                    return

                fields = extract_session_fields(res["data"], room_name)
                if not fields.get("livekit_url") or not fields.get("access_token"):
                    # Clean up immediately if session created without usable connection fields.
                    try:
                        end_voice_session(cfg, fields.get("room_name") or room_name)
                    except requests.RequestException:
                        pass
                    self._send_json(502, {"error": "Start session response missing LiveKit URL or token"})
                    return

                active_rooms.add(fields["room_name"])
                print(f"[VOICE] Started room={fields['room_name']} (HTTP {res['status_code']}, {res['elapsed']:.2f}s)")
                self._send_json(
                    200,
                    {
                        "livekitUrl": fields["livekit_url"],
                        "token": fields["access_token"],
                        "roomName": fields["room_name"],
                        "statusCode": res["status_code"],
                        "elapsedSeconds": round(res["elapsed"], 2),
                    },
                )
                return

            if self.path == "/api/voice/end":
                room_name = str(body.get("roomName") or "").strip()
                if not room_name:
                    self._send_json(400, {"error": "roomName is required"})
                    return
                try:
                    res = end_voice_session(cfg, room_name)
                except requests.Timeout:
                    self._send_json(504, {"error": "Lyzr end session request timed out"})
                    return
                except requests.RequestException as exc:
                    self._send_json(502, {"error": f"Lyzr network error: {type(exc).__name__}"})
                    return
                finally:
                    active_rooms.discard(room_name)

                print(f"[VOICE] Ended room={room_name} (HTTP {res['status_code']}, {res['elapsed']:.2f}s)")
                self._send_json(
                    200 if res["status_code"] in (200, 201, 204) else res["status_code"],
                    {
                        "roomName": room_name,
                        "statusCode": res["status_code"],
                        "elapsedSeconds": round(res["elapsed"], 2),
                    },
                )
                return

            self._send_json(404, {"error": "Not found"})

    server = http.server.ThreadingHTTPServer((host, port), VoiceTestHandler)

    def cleanup_all() -> None:
        for r in list(active_rooms):
            try:
                end_voice_session(cfg, r)
                print(f"[CLEANUP] Ended active room={r}")
            except Exception:
                pass
            active_rooms.discard(r)

    def handle_sig(*_args: Any) -> None:
        cleanup_all()
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, handle_sig)
    signal.signal(signal.SIGTERM, handle_sig)

    print(f"WeaveID Voice Test UI running at http://{host}:{port}/")
    print("Press Ctrl+C to stop and clean up any active voice sessions.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down local voice test server...")
    finally:
        cleanup_all()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
