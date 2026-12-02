# WeaveID Backend

Direct-to-buyer handloom marketplace backend with **fabric patch fingerprinting** (`pgvector`) and **milestone escrow**, built with Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL (`pgvector`), Redis, and S3-compatible private object storage (MinIO in development).

## Repository Layout

```text
WeaveID-main/
├── compose.yaml               # Full stack: api, postgres (pgvector), redis, minio, migrate (+ datasets profile)
├── Dockerfile                 # Dataset downloader container (non-root Python 3.12)
├── scripts/download_datasets.py
├── .env.example               # Required environment variables (no secrets committed)
├── .github/workflows/ci.yml   # ruff + bandit + pip-audit + alembic + pytest (pgvector + redis)
└── backend/
    ├── Dockerfile             # Multi-stage non-root runtime image (uid 10001)
    ├── requirements.txt       # Pinned runtime dependencies
    ├── requirements-dev.txt   # Pinned test & security-audit dependencies
    ├── alembic.ini
    ├── alembic/versions/0001_initial.py
    ├── app/
    │   ├── main.py            # FastAPI factory, CORS allowlist, security headers, body size cap
    │   ├── api/               # deps.py + v1 routers
    │   ├── core/              # config, security (Argon2 + JWT), logging (PII redaction), errors, rate_limit
    │   ├── db/                # SQLAlchemy 2.0 base, EmbeddingVector, session factory
    │   ├── models/            # ORM models + DB CHECK constraints + append-only audit_log trigger
    │   ├── schemas/           # Strict Pydantic v2 request/response models (extra="forbid")
    │   ├── services/          # auth, images, storage, fingerprint, ml/, payments/, idempotency, escrow/, negotiation, agent
    │   └── seed.py            # Idempotent dev seed script (reads passwords from env vars)
    └── tests/                 # Auth, uploads, IDOR, escrow state machine, webhooks, migrations
```

## Quick Start (Docker Compose)

1. Create `.env` from `.env.example` and populate strong random secrets:

   ```bash
   cp .env.example .env
   # Replace each CHANGE_ME_* value with output from:
   openssl rand -hex 32
   ```

2. Start PostgreSQL (`pgvector`), Redis, MinIO (private bucket), run Alembic migrations, and launch the API:

   ```bash
   docker compose up --build
   ```

   - API: `http://127.0.0.1:8000` (Swagger UI in `dev` mode: `http://127.0.0.1:8000/docs`)
   - Health check: `GET http://127.0.0.1:8000/healthz`

3. (Optional) Seed sample `admin`, `weaver`, and `buyer` accounts after setting `WEAVEID_SEED_*_PASSWORD` in `.env`:

   ```bash
   docker compose exec api python -m app.seed
   ```

4. Run the existing Hugging Face dataset downloader at any time:

   ```bash
   docker compose --profile datasets run --rm datasets
   ```

## Local Development & Running Tests / Security Checks

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# Lint + static security analysis + dependency CVE audit + test suite
ruff check app tests alembic
bandit -c pyproject.toml -r app -ll
pip-audit -r requirements.txt
pytest -q
```

To run `pytest` against a live PostgreSQL + `pgvector` instance instead of the self-contained SQLite fallback, set `WEAVEID_TEST_DATABASE_URL=postgresql+psycopg://...`.

## Security Highlights

- **Input & SQL safety:** Strict Pydantic v2 models (`extra="forbid"`) on every payload; 100% SQLAlchemy 2.0 ORM / bound parameters (zero raw SQL string interpolation).
- **Auth & sessions:** Argon2id password hashing with dummy-hash timing equalisation; 15-minute `HS256` JWT access tokens pinned to issuer/audience; SHA-256-hashed rotating refresh tokens with reuse detection that revokes the entire token family; exponential account lockout/backoff on failed logins.
- **Weaver approval gates & agent-scoped tokens:** Listings require `draft -> approved -> published` by the owning weaver (repricing resets to `draft`). Negotiated orders require weaver acceptance. `POST /api/v1/auth/agent-token` mints a `scope="agent_propose"` token for autonomous agent runtimes that can propose drafts/prices/counters while being server-blocked from approving, publishing, or accepting orders.
- **Object-level authorization (IDOR protection):** Ownership/party checks enforced on listings, images, fingerprints, negotiations, commissions, and agent actions; buyer listing responses strip the weaver's private `price_floor_paise` and `max_discount_bps`.
- **Image upload pipeline:** Capped streaming read, Content-Type allowlist (`image/jpeg`, `image/png`, `image/webp`), magic-byte header verification, Pillow decompression-bomb guard (`MAX_IMAGE_PIXELS`) + `verify()`, full pixel copy onto a clean canvas stripping all EXIF/GPS/XMP/IPTC metadata, random UUID object keys in a private bucket served only via short-lived presigned URLs.
- **Escrow & payment integrity:** Pure state machine (`CREATED -> FUNDED -> YARN_RELEASED -> PROGRESS_SUBMITTED -> DELIVERED_VERIFIED -> RELEASED`, plus `CANCELLED` and `DISPUTED`), `SELECT ... FOR UPDATE` row locking + optimistic `version` check + DB conservation `CHECK` constraints, mandatory `Idempotency-Key` header on payment/escrow mutations, timestamped HMAC-SHA256 webhook verification with replay deduplication, and a DB-trigger-enforced append-only `audit_log`.
- **HTTP & runtime hardening:** Explicit CORS allowlist (no wildcards; HTTPS enforced in `prod`), `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, HSTS in `prod`, streaming request body size cap, sanitized error handler (zero stack traces), JSON logs with automatic PII/token redaction, and non-root read-only container execution (`uid 10001`, `cap_drop: [ALL]`).

## Plugging in Real ML Models & Payment Provider

- **ML (`backend/app/services/ml/`):** Implement `LoomClassifier` and `PatchEmbedder` in `base.py` (using weights trained on the datasets in this repo) and return them from `get_classifier()` / `get_embedder()`. Note: changing `EMBEDDING_DIM` (default `512`) requires an Alembic migration.
- **Payments (`backend/app/services/payments/`):** Implement `PaymentProvider` in `base.py` (e.g., Razorpay Route / X in test mode) and wire `get_payment_provider()` via `WEAVEID_PAYMENT_PROVIDER`.

## API Endpoints (`/api/v1`)

| Method | Path | Auth / Role | Notes |
|---|---|---|---|
| `GET` | `/healthz` | Public | Liveness check |
| `POST` | `/api/v1/auth/register` | Public (rate-limited) | Register `weaver` or `buyer` |
| `POST` | `/api/v1/auth/login` | Public (rate-limited + lockout) | Issues 15m access JWT + refresh token |
| `POST` | `/api/v1/auth/refresh` | Public (rate-limited) | Rotates refresh token (reuse revokes family) |
| `POST` | `/api/v1/auth/logout` | Bearer | Revokes refresh token family |
| `GET` | `/api/v1/auth/me` | Bearer | Current user profile |
| `POST` | `/api/v1/auth/agent-token` | `weaver` | Mints 15m `agent_propose`-scoped token |
| `GET` | `/api/v1/weavers/me/profile` | `weaver` | Read own weaver craft profile |
| `PUT` | `/api/v1/weavers/me/profile` | `weaver` | Update own weaver craft profile |
| `GET` | `/api/v1/weavers/{weaver_id}/profile` | Public | Public weaver profile |
| `POST` | `/api/v1/images` | Bearer (rate-limited) | Validated, EXIF/GPS-stripped private upload |
| `GET` | `/api/v1/images/{image_id}/url` | Authorized viewer | Short-lived presigned GET URL |
| `GET` | `/api/v1/listings` | Public | Browse published listings (no floor leaked) |
| `GET` | `/api/v1/listings/mine` | `weaver` | List weaver's own listings (all statuses) |
| `POST` | `/api/v1/listings` | `weaver` | Create listing in `draft` |
| `GET` | `/api/v1/listings/{listing_id}` | Public / Owner | Owner view includes floor & discount bounds |
| `PATCH` | `/api/v1/listings/{listing_id}` | Owning `weaver` | Commercial edits reset status to `draft` |
| `POST` | `/api/v1/listings/{listing_id}/approve` | Owning `weaver` | `draft -> approved` |
| `POST` | `/api/v1/listings/{listing_id}/publish` | Owning `weaver` | `approved -> published` |
| `POST` | `/api/v1/listings/{listing_id}/archive` | Owning `weaver` | Archive listing |
| `POST` | `/api/v1/fingerprints` | `weaver` | Runs handloom classifier, then stores embedding |
| `GET` | `/api/v1/fingerprints/mine` | `weaver` | List weaver's registered fingerprints |
| `GET` | `/api/v1/fingerprints/{fingerprint_id}` | Authorized viewer | Fingerprint metadata |
| `POST` | `/api/v1/fingerprints/{fingerprint_id}/verify` | Authorized viewer | Compare probe patch photo vs registry |
| `GET` | `/api/v1/negotiations` | Party / `admin` | List caller's negotiations |
| `POST` | `/api/v1/negotiations` | `buyer` | Start negotiation (bounded by floor & max discount) |
| `GET` | `/api/v1/negotiations/{negotiation_id}` | Party / `admin` | Read negotiation + offer history |
| `POST` | `/api/v1/negotiations/{negotiation_id}/offers` | Party | Counter-offer (bounded by floor & max discount) |
| `POST` | `/api/v1/negotiations/{negotiation_id}/accept` | Owning `weaver` | Weaver approves -> creates `Commission(CREATED)` |
| `POST` | `/api/v1/negotiations/{negotiation_id}/reject` | Party | Close negotiation |
| `GET` | `/api/v1/commissions` | Party / `admin` | List caller's commissions |
| `POST` | `/api/v1/commissions` | `buyer` + `Idempotency-Key` | Create commission from published listing |
| `GET` | `/api/v1/commissions/{id}` | Party / `admin` | Read commission & escrow ledger |
| `POST` | `/api/v1/commissions/{id}/attach-fingerprint` | Owning `weaver` | Bind finished cloth's fingerprint prior to delivery |
| `POST` | `/api/v1/commissions/{id}/fund` | Owning `buyer` + `Idempotency-Key` | `CREATED -> FUNDED` |
| `POST` | `/api/v1/commissions/{id}/release-yarn` | Owning `buyer` + `Idempotency-Key` | `FUNDED -> YARN_RELEASED` |
| `POST` | `/api/v1/commissions/{id}/progress` | Owning `weaver` | `YARN_RELEASED -> PROGRESS_SUBMITTED` |
| `POST` | `/api/v1/commissions/{id}/verify-delivery` | Owning `buyer` + `Idempotency-Key` | `PROGRESS_SUBMITTED -> DELIVERED_VERIFIED` |
| `POST` | `/api/v1/commissions/{id}/release-final` | Owning `buyer` + `Idempotency-Key` | `DELIVERED_VERIFIED -> RELEASED` |
| `POST` | `/api/v1/commissions/{id}/cancel` | Party + `Idempotency-Key` | `CREATED/FUNDED -> CANCELLED` (full refund if funded) |
| `POST` | `/api/v1/commissions/{id}/dispute` | Party | Freeze into `DISPUTED` |
| `GET` | `/api/v1/agent/actions` | `weaver` / `agent_propose` | List proposed & decided agent actions |
| `POST` | `/api/v1/agent/propose/listing` | `weaver` / `agent_propose` | Propose listing draft (non-binding) |
| `POST` | `/api/v1/agent/propose/price` | `weaver` / `agent_propose` | Propose price & floor (non-binding) |
| `POST` | `/api/v1/agent/propose/outreach` | `weaver` / `agent_propose` | Propose buyer outreach copy (non-binding) |
| `POST` | `/api/v1/agent/propose/counter-offer` | `weaver` / `agent_propose` | Propose bounded counter-offer (non-binding) |
| `POST` | `/api/v1/agent/actions/{action_id}/decide` | Human `weaver` only | Approve (executes action) or reject |
| `POST` | `/api/v1/webhooks/payments` | `X-WeaveID-Signature` HMAC | Verified, replay-protected payment webhook |
| `GET` | `/api/v1/admin/audit-logs` | `admin` | Filterable append-only audit log |
| `GET` | `/api/v1/admin/disputes` | `admin` | List disputes |
| `POST` | `/api/v1/admin/disputes/{dispute_id}/resolve` | `admin` + `Idempotency-Key` | `DISPUTED -> RELEASED` or `CANCELLED` |
