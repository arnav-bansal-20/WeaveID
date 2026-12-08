# WeaveID Security Audit Report

## Scope & Methodology
Static source scan across `backend/app/`, `backend/app/static/`, and `test_voice_agent.py` combined with live 5-actor (`Artisan A`, `Artisan B`, `Buyer A`, `Buyer B`, `Admin`) penetration checks against protected API endpoints.

## Security Findings & Remediation Status

| ID | Severity | Finding | Module | Status |
| --- | --- | --- | --- | --- |
| SEC-01 | **HIGH** | In `_build_sanitized_backend_context`, `payload.negotiation_id` was queried without participant authorization, allowing any authenticated user to inject another user's negotiation unit price & status into LLM prompt context (probe returned HTTP `200`). | [chat.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/routers/chat.py) | **FIXED** (`_authorize_chat_negotiation` added; returns `403`, verified by regression test) |
| SEC-02 | **MEDIUM** | `POST /api/chat/voice-proposal` accepted arbitrary `proposed_action` strings and allowed non-owners to attach proposals to another artisan's `product_id`. | [chat.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/routers/chat.py) | **FIXED** (Allowlist enforced; non-owner receives `403` and `payment_release` rejected `422`) |
| SEC-03 | **MEDIUM** | `StaticFiles` mounts `/storage/verification_images` without authentication; UUID filenames prevent enumeration, though authenticated streaming would add defense-in-depth. | [main.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/main.py) | **OPEN (LOW RISK)** (`UUID` unguessable; `/storage/fingerprints` & `/storage/escrow_evidence` remain unmounted) |
| SEC-04 | **LOW** | `config.py` defines fallback `jwt_secret_key="dev-only-insecure-fallback-change-me"`; `create_app()` previously did not forbid starting in `production` mode with that default. | [main.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/main.py), [config.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/config.py) | **FIXED** (`create_app()` raises `RuntimeError` if `app_env=="production"` uses default secret) |
| SEC-05 | **LOW** | `SlidingWindowRateLimiter` is in-memory per process; multi-worker deployments would require Redis-backed limits. | [rate_limiter.py](file:///c:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/backend/app/utils/rate_limiter.py) | **DOCUMENTED** (Single-process local deployment safe) |

## Verified Controls (Passed Probes)
- **Secret Hygiene:** Zero `.env` secrets or API keys exposed in HTML files (`fingerprint_demo.html`, `business_demo.html`, `escrow_demo.html`, `test_voice_agent.py` UI), API logs, or OpenAPI responses. `.env` holds `LYZR_API_KEY` (`len=47`) and `JWT_SECRET_KEY` (`len=44`).
- **Admin Privilege Escalation Blocked:** `POST /api/auth/register` with `"role": "admin"` returns HTTP `422` (Pydantic `Literal["artisan", "buyer"]`) + `403` guard.
- **Confidential Pricing Protected:** Buyers querying `/api/products/{id}`, `/api/pricing/calculate`, `/api/pricing/validate-offer`, and `/api/chat` receive `[]` secret fields (`production_cost_paise`, `minimum_acceptable_price_paise`, `max_discount_pct` strictly omitted).
- **Object-Level Isolation Verified:** Cross-artisan edits (`403`), cross-buyer order/escrow/notification access (`403`), cross-user approval execution (`403`), cross-user fingerprint view (`403`), and chat/voice session hijacking (`403`) all rejected.
- **Upload & SQL Safety:** Pillow decode verification, UUID filenames with `.name` sanitization prevent path traversal, `max_image_upload_bytes` (5 MB) & `max_request_body_bytes` (6 MB) enforced, parameterized SQLAlchemy ORM queries prevent SQL injection.
