# WeaveID Backend Test Results

- **Test Suite:** `backend/tests/test_weaveid_backend.py`
- **Test Database:** Isolated temporary SQLite database per test (`tmp_path / "test_weaveid.db"`).
- **Mocking Scope:** External Lyzr HTTP calls (`LyzrClient`) were mocked ONLY in unit tests (`test_ai_chat_and_voice_session_isolation`) to conserve Lyzr credits. Live Lyzr API connectivity was verified separately via `test_lyzr_api.py` (5/5 HTTP 200) and `test_voice_agent.py --test-api` (`HTTP 200` start / `HTTP 204` end).

## Pytest Results (`9/9 passed`)

1. `test_health_and_seeded_counts` — **PASSED** (`catalogue_count == 123`, `simulated_buyers_count == 30`)
2. `test_sqlite_foreign_keys_and_alembic_migration` — **PASSED** (Alembic `upgrade head` creates all 22 tables; `PRAGMA foreign_keys == 1`)
3. `test_registration_login_jwt_and_admin_block` — **PASSED** (Blocks `admin` self-registration `403`, Argon2 hashing verified, wrong password `401`, expired JWT `401`)
4. `test_catalogue_routes_filters_and_all_123_image_paths` — **PASSED** (Facet routes, search/region/gender filters, all 123 `/assets/clothing/...` URLs return HTTP 200)
5. `test_artisan_profile_and_role_protection` — **PASSED** (`401`/`403` role guards + profile PATCH)
6. `test_products_ownership_privacy_approval_and_image_upload` — **PASSED** (Draft default, cross-artisan `403`, unapproved publish `403`, approved publish `200`, private pricing hidden from buyer, valid PNG upload & invalid ext/bytes rejection `400`)
7. `test_business_rules_floor_and_inventory` — **PASSED** (Minimum permitted price `max(floor, ceil(asking * (1 - discount/100)))` and stock over-commitment rejection)
8. `test_ai_chat_and_voice_session_isolation` — **PASSED** (Mocked Lyzr client; verifies user session ownership isolation `403`)
9. `test_simulated_buyers_imported_without_fabricated_contacts` — **PASSED** (30 simulated buyers `WB001`–`WB030`, `is_simulated=true`)
