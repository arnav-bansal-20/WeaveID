# WeaveID Backend Performance & Reliability Benchmark

- **Hardware / Environment:** `Windows-11-10.0.26300-SP0`, `16 logical CPUs`, Python `3.13.14`

| Operation | Measured Latency | Notes |
| --- | ---: | --- |
| Live `GET /health` (DB ping) | `8.74 ms` | Live Uvicorn + SQLite `weaveid.db` |
| Live `123 x GET /assets/clothing/*.webp` | `281.5 ms` | All 123 WebP images sequentially over HTTP |
| Auth `POST /api/auth/login` (Argon2 + JWT) | `41.32 ms` | Local `TestClient` |
| Buyer Matching (30 DB buyers) | `52.99 ms` | Deterministic scoring & persistence |
| Fabric Fingerprint Register (1st DINOv2 init) | `4909.38 ms` | Includes one-time HuggingFace weight load into memory |
| Fabric Verification Avg (SIFT+ORB+RANSAC+DINOv2) | `140.7 ms` | Warm cached `FabricFingerprintEngine` |
| 20 Concurrent `GET /api/catalogue` Requests | `108.41 ms` | 8 worker threads (`all_200=True`) |
| Live Lyzr Core Agent (`6b10f5b24ff17e921e241164`) | `3113 – 7188 ms` | Live external HTTPS calls (3 samples) |
| Live Lyzr Voice Start / End (`6b10fdf36793953bba764c57`) | `1256.49 ms` / `241.75 ms` | Live external LiveKit provisioning & teardown |

## Reliability Observations
- DINOv2 weights load lazily once per `FabricFingerprintEngine` instance; **recommendation for production Uvicorn:** instantiate `FabricFingerprintEngine` once via `@lru_cache` / app lifespan instead of per-request `get_fingerprint_engine` when traffic scales, to keep RAM constant under multi-request concurrency.
- Database sessions clean up reliably via FastAPI `yield db` dependency; HTTPX clients use `async with` context managers.
