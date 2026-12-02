from __future__ import annotations

import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.core import config as config_mod
from app.core.logging import JsonFormatter
from tests.conftest import auth_headers, register_and_login


def test_register_login_me_and_block_admin_self_registration(client: TestClient):
    # Admin self-registration is blocked at the schema layer.
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "evil@test.example", "password": "StrongPass123!", "role": "admin", "display_name": "Evil"},
    )
    assert r.status_code == 422

    # Unknown extra fields (mass-assignment attempt) are rejected.
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "u@test.example",
            "password": "StrongPass123!",
            "role": "buyer",
            "display_name": "User",
            "is_active": True,
        },
    )
    assert r.status_code == 422

    # Weak password rejected, and password value is NOT echoed in error response.
    weak = "onlyletters"
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "u@test.example", "password": weak, "role": "buyer", "display_name": "User"},
    )
    assert r.status_code == 422
    assert weak not in r.text

    weaver = register_and_login(client, "weaver1@test.example", "weaver")
    me = client.get("/api/v1/auth/me", headers=auth_headers(weaver["access"]))
    assert me.status_code == 200
    assert me.json()["role"] == "weaver"


def test_refresh_token_rotation_and_reuse_detection_revokes_family(client: TestClient):
    u = register_and_login(client, "rotate@test.example", "buyer")
    rt1 = u["refresh"]

    rot = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert rot.status_code == 200
    rt2 = rot.json()["refresh_token"]
    assert rt2 != rt1

    # Attacker replays the already-rotated rt1 -> detected, revokes the ENTIRE token family!
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert replay.status_code == 401

    # Legitimate holder's rt2 in the same family is now also revoked, forcing clean re-authentication.
    after = client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert after.status_code == 401


def test_logout_revokes_refresh_token(client: TestClient):
    u = register_and_login(client, "logout@test.example", "buyer")
    out = client.post("/api/v1/auth/logout", json={"refresh_token": u["refresh"]}, headers=auth_headers(u["access"]))
    assert out.status_code == 204
    again = client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh"]})
    assert again.status_code == 401


def test_account_lockout_on_repeated_failed_logins(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WEAVEID_RATE_LIMIT_AUTH_PER_MINUTE", "100")
    monkeypatch.setenv("WEAVEID_LOGIN_MAX_FAILURES", "3")
    config_mod.get_settings.cache_clear()

    register_and_login(client, "victim@test.example", "buyer")
    for _ in range(3):
        r = client.post("/api/v1/auth/login", json={"email": "victim@test.example", "password": "WrongPassword1"})
        assert r.status_code == 401

    # Next attempt even with the RIGHT password hits account lockout (429 + Retry-After).
    locked = client.post("/api/v1/auth/login", json={"email": "victim@test.example", "password": "StrongPass123!"})
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) >= 1


def test_strict_auth_rate_limiting(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WEAVEID_RATE_LIMIT_AUTH_PER_MINUTE", "3")
    config_mod.get_settings.cache_clear()

    statuses = [
        client.post("/api/v1/auth/login", json={"email": f"x{i}@test.example", "password": "NoSuchUser1!"}).status_code
        for i in range(4)
    ]
    assert statuses[:3] == [401, 401, 401]
    assert statuses[3] == 429


def test_security_headers_body_limit_and_no_stack_trace_leak(db_session_factory, fake_redis, mem_storage, monkeypatch):
    monkeypatch.setenv("WEAVEID_MAX_REQUEST_BYTES", "2048")
    config_mod.get_settings.cache_clear()

    from app.db.session import get_db
    from app.main import create_app
    from app.services.storage import get_storage

    app = create_app()

    def _override_db():
        s = db_session_factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_storage] = lambda: mem_storage

    @app.get("/boom")
    def _boom():
        raise RuntimeError("secret_internal_db_hostname_leak")

    with TestClient(app, raise_server_exceptions=False) as c:
        ok = c.get("/healthz")
        assert ok.status_code == 200
        assert ok.headers["x-content-type-options"] == "nosniff"
        assert ok.headers["x-frame-options"] == "DENY"
        assert "default-src 'none'" in ok.headers["content-security-policy"]
        assert ok.headers["cache-control"] == "no-store"
        assert "x-request-id" in ok.headers

        big = c.post("/api/v1/auth/login", content=b"a" * 5000, headers={"content-type": "application/json"})
        assert big.status_code == 413

        err = c.get("/boom")
        assert err.status_code == 500
        assert "secret_internal_db_hostname_leak" not in err.text
        assert "Traceback" not in err.text
        assert err.json()["error"]["code"] == "internal_error"


def test_structured_logger_redacts_pii_and_tokens():
    fmt = JsonFormatter()
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="login for weaver@example.com with Bearer eyJhbGciOiJIUzI1NiJ9.aaa.bbb phone +91 9876543210",
        args=(),
        exc_info=None,
    )
    rec.password = "SuperSecret123"
    rec.refresh_token = "tok_xyz"
    line = fmt.format(rec)
    parsed = json.loads(line)
    assert "weaver@example.com" not in line
    assert "eyJhbGciOiJIUzI1NiJ9" not in line
    assert "9876543210" not in line
    assert "SuperSecret123" not in line
    assert "tok_xyz" not in line
    assert parsed["password"] == "[REDACTED]"
