"""Live API connectivity and capability test script for the WeaveID Lyzr Core Agent."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from typing import Any

import requests
from dotenv import load_dotenv

DEFAULT_AGENT_ID = "6b10f5b24ff17e921e241164"
DEFAULT_ENDPOINT = "https://agent-prod.studio.lyzr.ai/v3/inference/chat/"
USER_ID = "weaveid_test_user"
INITIAL_SESSION_ID = "weaveid_test_session_001"
REQUEST_TIMEOUT_SECONDS = 60


@dataclass
class TestResult:
    name: str
    passed: bool
    status_code: int | None
    elapsed_seconds: float
    detail: str


def extract_agent_text(payload: Any) -> str:
    """Extract the readable agent reply from common Lyzr JSON response shapes."""
    if isinstance(payload, str):
        return payload.strip()
    if isinstance(payload, dict):
        for key in ("response", "agent_response", "message", "output", "text", "reply"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        data = payload.get("data")
        if isinstance(data, dict):
            nested = extract_agent_text(data)
            if nested:
                return nested
    return ""


def classify_error(status_code: int | None, body_text: str) -> str:
    """Categorize HTTP/API failures without leaking secrets."""
    lower = body_text.lower()
    if status_code in (401, 403):
        return "Authentication error (invalid or unauthorized x-api-key)"
    if status_code == 402 or any(
        tok in lower for tok in ("insufficient credit", "out of credits", "no credits", "balance", "quota exceeded")
    ):
        return "Insufficient Lyzr credits or quota exceeded"
    if status_code == 429:
        return "Rate limit exceeded (HTTP 429)"
    if status_code is not None and status_code >= 500:
        return f"Lyzr server error (HTTP {status_code})"
    if status_code is not None and status_code >= 400:
        return f"Client/API error (HTTP {status_code})"
    return "Unexpected API error"


def run_chat_test(
    name: str,
    endpoint: str,
    api_key: str,
    agent_id: str,
    session_id: str,
    message: str,
    timeout: int = REQUEST_TIMEOUT_SECONDS,
) -> tuple[TestResult, bool]:
    """Send a single POST request to the Lyzr chat endpoint and report results.

    Returns (TestResult, should_abort_remaining_tests).
    """
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "user_id": USER_ID,
        "agent_id": agent_id,
        "session_id": session_id,
        "message": message,
    }

    print(f"\n=== Test: {name} ===")
    print(f"Session ID : {session_id}")
    print(f"Prompt     : {message}")

    start = time.perf_counter()
    try:
        resp = requests.post(endpoint, headers=headers, json=body, timeout=timeout)
    except requests.Timeout:
        elapsed = time.perf_counter() - start
        msg = f"Request timed out after {timeout}s"
        print(f"Status     : TIMEOUT ({elapsed:.2f}s)")
        print(f"Error      : {msg}")
        return TestResult(name, False, None, elapsed, msg), False
    except requests.RequestException as exc:
        elapsed = time.perf_counter() - start
        msg = f"Network/request failure: {type(exc).__name__}"
        print(f"Status     : CONNECTION ERROR ({elapsed:.2f}s)")
        print(f"Error      : {msg}")
        return TestResult(name, False, None, elapsed, msg), False

    elapsed = time.perf_counter() - start
    status = resp.status_code
    print(f"HTTP Status: {status}")
    print(f"Time       : {elapsed:.2f}s")

    raw_text = resp.text or ""
    if status != 200:
        err_kind = classify_error(status, raw_text)
        snippet = raw_text[:400].strip()
        print(f"Error      : {err_kind}")
        if snippet:
            print(f"Body       : {snippet}")
        abort = status in (401, 402, 403) or "credit" in err_kind.lower()
        return TestResult(name, False, status, elapsed, err_kind), abort

    try:
        data = resp.json()
    except ValueError:
        print("Error      : Invalid JSON in HTTP 200 response")
        print(f"Raw Body   : {raw_text[:400].strip()}")
        return TestResult(name, False, status, elapsed, "Invalid JSON response"), False

    agent_reply = extract_agent_text(data)
    if not agent_reply:
        formatted = json.dumps(data, ensure_ascii=False, indent=2)[:600]
        print("Error      : Response JSON did not contain a non-empty agent message")
        print(f"Payload    : {formatted}")
        return TestResult(name, False, status, elapsed, "Empty or unexpected response schema"), False

    print("Response   :")
    print(agent_reply)
    return TestResult(name, True, status, elapsed, "OK"), False


def main() -> int:
    # Force UTF-8 console output on Windows so Hindi/Devanagari responses render cleanly.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Test live WeaveID Lyzr Core Agent API connectivity.")
    parser.add_argument(
        "--initial-only",
        action="store_true",
        help="Run only the initial connectivity test to conserve credits.",
    )
    args = parser.parse_args()

    load_dotenv(override=False)

    api_key = os.getenv("LYZR_API_KEY", "").strip()
    agent_id = os.getenv("LYZR_CORE_AGENT_ID", DEFAULT_AGENT_ID).strip() or DEFAULT_AGENT_ID
    endpoint = os.getenv("LYZR_CHAT_ENDPOINT", DEFAULT_ENDPOINT).strip() or DEFAULT_ENDPOINT

    if not api_key:
        print("ERROR: LYZR_API_KEY is empty or missing in .env.")
        print("Please add your Lyzr API key to LYZR_API_KEY= in .env and re-run this script.")
        return 2

    print("WeaveID Lyzr Core Agent API Test")
    print(f"Endpoint   : {endpoint}")
    print(f"Agent ID   : {agent_id}")
    print("API Key    : [LOADED FROM .env - REDACTED]")

    results: list[TestResult] = []

    initial_res, abort = run_chat_test(
        name="Initial Connectivity Check",
        endpoint=endpoint,
        api_key=api_key,
        agent_id=agent_id,
        session_id=INITIAL_SESSION_ID,
        message="Hello, explain what WeaveID can do for Indian weavers.",
    )
    results.append(initial_res)

    if not initial_res.passed:
        print("\nInitial connectivity test failed; skipping capability tests to conserve Lyzr credits.")
    elif not args.initial_only:
        capability_tests = [
            (
                "Textile Knowledge Retrieval",
                "weaveid_test_session_002",
                "Briefly explain Assam Muga silk and Mekhela Chador, and state what cannot be inferred from visual appearance alone.",
            ),
            (
                "Market-Price Retrieval with Sources",
                "weaveid_test_session_003",
                "What are the WeaveID reference prices for Sambalpuri ikat and Chanderi silk sarees? Include sources and caveats.",
            ),
            (
                "Simulated Buyer Matching",
                "weaveid_test_session_004",
                "A weaver has 15 handloom Pochampally ikat sarees priced around INR 6,000 each. Which matching buyers from the WeaveID directory fit best, and why?",
            ),
            (
                "Hindi Language Response",
                "weaveid_test_session_005",
                "कृपया सरल हिंदी में बताएं कि WeaveID भारतीय बुनकरों की मदद कैसे करता है?",
            ),
        ]
        for test_name, sess_id, prompt in capability_tests:
            res, should_abort = run_chat_test(
                name=test_name,
                endpoint=endpoint,
                api_key=api_key,
                agent_id=agent_id,
                session_id=sess_id,
                message=prompt,
            )
            results.append(res)
            if should_abort:
                print("\nStopping remaining tests to avoid further errors or wasted credits.")
                break

    print("\n=== Test Summary ===")
    passed_count = sum(1 for r in results if r.passed)
    for r in results:
        tag = "PASS" if r.passed else "FAIL"
        code = str(r.status_code) if r.status_code is not None else "N/A"
        print(f"[{tag}] {r.name} | HTTP {code} | {r.elapsed_seconds:.2f}s | {r.detail}")
    print(f"Total: {passed_count}/{len(results)} passed")

    return 0 if passed_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
