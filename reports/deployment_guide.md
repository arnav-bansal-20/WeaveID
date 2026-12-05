# WeaveID — Deployment, LAN Mobile Access & Backup Guide

## 1. Unified Local Production Deployment (Zero Extra Cost / Single Entry Point)
WeaveID serves both the compiled React production frontend (`frontend/dist`) and all `89` FastAPI routes from a single local entry point (`http://127.0.0.1:8000/`):

1. **First-time or post-edit setup:**
   ```bat
   setup_weaveid.bat
   ```
   *(Checks `.venv` & `node_modules`, runs non-destructive `alembic upgrade head`, builds `frontend/dist` with lazy `livekit-client` chunking.)*
2. **Verify readiness (no secrets printed):**
   ```bat
   check_weaveid.bat
   ```
3. **One-click start & browser launch:**
   ```bat
   start_weaveid.bat
   ```
   - Opens **http://127.0.0.1:8000/** automatically once `/health` returns `ok`.
   - Local catalogue browsing (`123` `.webp` images), SQLite records, uploaded swatches, and cached DINOv2/SIFT/ORB/RANSAC fabric verification run **offline without external APIs**; **Lyzr Core Chat & LiveKit Voice require internet connectivity**.
4. **Optional Developer Hot-Reload Mode (`Vite :5173` + `FastAPI :8000`):**
   ```bat
   start_weaveid.bat --dev
   ```
5. **Safe Shutdown (terminates ONLY WeaveID processes):**
   ```bat
   stop_weaveid.bat
   ```

---

## 2. Optional Mobile Access on Local Wi-Fi (Restricted LAN Demo Mode)
To demonstrate browsing from a phone or tablet on the **same local Wi-Fi network** without publishing publicly:

1. **Find your PC's local Wi-Fi IPv4 address (PowerShell):**
   ```powershell
   Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -match 'Wi-Fi|Ethernet' -and $_.IPAddress -notlike '169.254*' } | Select-Object InterfaceAlias, IPAddress
   ```
   Suppose your local IP is `192.168.1.42`.
2. **Launch in restricted LAN mode (binds `0.0.0.0:8000` with explicit origin allowlist):**
   ```bat
   start_weaveid.bat --lan
   ```
   `manage_servers.py` automatically appends `http://<YOUR_LAN_IP>:8000` to `CORS_ORIGINS` strictly for that session (or configure `VITE_API_BASE=http://<YOUR_LAN_IP>:8000` if running separate Vite dev mode).
3. **Allow local TCP port `8000` in Windows Defender Firewall (Private profile only):**
   ```powershell
   New-NetFirewallRule -DisplayName "WeaveID Local LAN Demo 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Profile Private -Action Allow
   ```
   *(Remove after demo with `Remove-NetFirewallRule -DisplayName "WeaveID Local LAN Demo 8000"`.)*
4. **Browser Secure-Context Requirement for Camera & Microphone (CRITICAL):**
   - Browsers allow `getUserMedia` (LiveKit microphone & live camera capture) **only on `http://localhost` / `http://127.0.0.1` OR `https://`**.
   - Over plain `http://192.168.x.x:8000`, your phone **can browse catalogues, use text AI, upload gallery cloth photos, manage orders, and track escrow**, **but live mic & inline camera capture will be blocked by browser security rules**.
   - **Zero-Cost HTTPS Solution for Phone Mic/Camera over LAN:**
     Use locally trusted TLS certificates via [`mkcert`](https://github.com/FiloSottile/mkcert) or local self-signed certs + Uvicorn SSL:
     ```powershell
     mkcert -install
     mkcert 192.168.1.42 localhost 127.0.0.1
     .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8443 --ssl-keyfile 192.168.1.42+2-key.pem --ssl-certfile 192.168.1.42+2.pem
     ```
     Then open `https://192.168.1.42:8443/` on the phone (after trusting the local CA if using `mkcert`). **Never expose port `8000`/`8443` publicly on untrusted networks.**

---

## 3. Backup & Restoration Summary
- Full secret-free archive instructions live in [docs/backup_and_recovery.md](file:///C:/Users/Aaditya%20Bhaduriya/OneDrive/Desktop/WeaveID/docs/backup_and_recovery.md).
- Restarting or running `setup_weaveid.bat` runs idempotent Alembic upgrades (`alembic upgrade head`) and **never resets `backend/weaveid.db` or uploaded files in `backend/storage/`**.
- To reset ONLY demonstration accounts safely without touching real users or breaking immutable ledger triggers:
  ```powershell
  .\.venv\Scripts\python.exe -m backend.scripts.seed_demo --reset-demo
  ```
