"""WeaveID Windows setup, readiness check, unified/dev launcher, and safe shutdown utility."""

from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
PID_FILE = ROOT / ".weaveid_pids.json"
LOG_DIR = ROOT / "logs"

REQUIRED_ENV_KEYS = (
    "LYZR_API_KEY",
    "LYZR_CORE_AGENT_ID",
    "LYZR_VOICE_AGENT_ID",
    "LYZR_CHAT_ENDPOINT",
)


def _is_listening(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1.5) as resp:
            return 200 <= resp.status < 400
    except Exception:
        return False


def _fetch_json(url: str) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=2.5) as resp:
            if 200 <= resp.status < 400:
                return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    return None


def _venv_python() -> Path:
    if os.name == "nt":
        return ROOT / ".venv" / "Scripts" / "python.exe"
    return ROOT / ".venv" / "bin" / "python"


def _npm_bin() -> str:
    if os.name == "nt":
        return shutil.which("npm.cmd") or "npm.cmd"
    return shutil.which("npm") or "npm"


def _kill_pid_tree(pid: int) -> bool:
    if os.name == "nt":
        res = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
            check=False,
        )
        return res.returncode == 0
    try:
        os.killpg(os.getpgid(pid), signal.SIGTERM)
        return True
    except Exception:
        try:
            os.kill(pid, signal.SIGTERM)
            return True
        except Exception:
            return False


def _read_env_keys() -> tuple[dict[str, bool], list[str]]:
    env_file = ROOT / ".env"
    found: dict[str, str] = {}
    warnings: list[str] = []
    if env_file.is_file():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            found[key] = v.strip()
            if key.endswith("LYZR_CORE_AGENT_ID") and key != "LYZR_CORE_AGENT_ID":
                warnings.append(f"Unexpected key prefix '{key}' in .env (using app.config default cleanly)")

    venv_py = _venv_python()
    effective_core_ok = False
    if venv_py.is_file():
        res = subprocess.run(
            [str(venv_py), "-c", "import sys; sys.path.insert(0, 'backend'); from app.config import get_settings; s = get_settings(); print(int(bool(s.lyzr_core_agent_id)))"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        effective_core_ok = res.returncode == 0 and res.stdout.strip() == "1"

    status = {k: bool(found.get(k) or os.environ.get(k)) for k in (*REQUIRED_ENV_KEYS, "JWT_SECRET_KEY")}
    if not status["LYZR_CORE_AGENT_ID"] and effective_core_ok:
        status["LYZR_CORE_AGENT_ID"] = True
    return status, warnings


def _check_database() -> tuple[bool, str]:
    venv_py = _venv_python()
    if not venv_py.is_file():
        return False, "Virtualenv python missing"
    code = (
        "import sys; sys.path.insert(0, 'backend'); "
        "from sqlalchemy import text; "
        "from app.database import SessionLocal; "
        "db = SessionLocal(); "
        "c = db.execute(text('SELECT count(*) FROM catalogue_items')).scalar(); "
        "b = db.execute(text('SELECT count(*) FROM buyer_profiles WHERE is_simulated=1')).scalar(); "
        "print(f'catalogue={c},sim_buyers={b}')"
    )
    res = subprocess.run([str(venv_py), "-c", code], cwd=str(ROOT), capture_output=True, text=True, check=False)
    if res.returncode != 0:
        return False, (res.stderr or res.stdout).strip().splitlines()[-1]
    return True, res.stdout.strip()


def check_readiness() -> int:
    print("==================================================")
    print("  WeaveID - Environment & Readiness Check")
    print("==================================================")
    issues = 0

    venv_py = _venv_python()
    print(f"  [{'OK' if venv_py.is_file() else 'FAIL'}] Python virtualenv: {venv_py}")
    if not venv_py.is_file():
        issues += 1

    node_bin = shutil.which("node")
    node_ver = ""
    if node_bin:
        nres = subprocess.run([node_bin, "--version"], capture_output=True, text=True, check=False)
        node_ver = nres.stdout.strip()
    print(f"  [{'OK' if node_bin else 'FAIL'}] Node.js runtime: {node_ver or 'NOT FOUND'}")
    if not node_bin:
        issues += 1

    batch_ok = all((ROOT / b).is_dir() for b in ("batch01", "batch02", "batch3", "batch4", "batch5"))
    manifest_ok = (ROOT / "assets" / "catalogue_manifest.csv").is_file()
    print(f"  [{'OK' if (batch_ok and manifest_ok) else 'WARN'}] Catalogue batch01-batch5 & manifest present")

    env_status, env_warnings = _read_env_keys()
    print(f"  [{'OK' if (ROOT / '.env').is_file() else 'WARN'}] .env file present")
    for w in env_warnings:
        print(f"    [WARN] {w}")
    for k, ok in env_status.items():
        status_tag = "SET" if ok else "MISSING"
        print(f"    - {k}: {status_tag} (value redacted)")
        if not ok and k in REQUIRED_ENV_KEYS:
            issues += 1

    db_ok, db_msg = _check_database()
    print(f"  [{'OK' if db_ok else 'FAIL'}] SQLite Database: {db_msg}")
    if not db_ok:
        issues += 1

    for ds in ("TextileClass-7", "Fabric-WeaveNet", "HandloomGCN", "Neural-Loom"):
        exists = (ROOT / "datasets" / ds).is_dir()
        print(f"  [{'OK' if exists else 'WARN'}] Dataset {ds}")

    dist_index = ROOT / "frontend" / "dist" / "index.html"
    print(f"  [{'OK' if dist_index.is_file() else 'WARN'}] Production React build (frontend/dist/index.html)")

    live_health = _fetch_json("http://127.0.0.1:8000/health")
    if live_health:
        print(f"  [LIVE] Running Backend Health: {live_health}")
    else:
        print("  [INFO] Backend not currently running on port 8000 (run start_weaveid.bat to launch).")

    live_ui = _is_listening("http://127.0.0.1:8000/") or _is_listening("http://127.0.0.1:5173/")
    print(f"  [{'LIVE' if live_ui else 'INFO'}] Frontend availability: {'reachable' if live_ui else 'not currently serving'}")

    return 0 if issues == 0 else 1


def setup_project(args: list[str] | None = None) -> int:
    print("==================================================")
    print("  WeaveID - Safe Project Setup & Build")
    print("==================================================")
    venv_py = _venv_python()
    if not venv_py.is_file():
        print("[ERROR] Create .venv first: python -m venv .venv && .venv\\Scripts\\pip install -r backend\\requirements.txt")
        return 1

    if args and "--install-python" in args:
        print("[STEP 0/4] Verifying Python requirements from backend/requirements.txt...")
        r_pip = subprocess.run([str(venv_py), "-m", "pip", "install", "-r", "backend/requirements.txt"], cwd=str(ROOT), check=False)
        if r_pip.returncode != 0:
            return r_pip.returncode

    if not (ROOT / ".env").is_file() and (ROOT / ".env.example").is_file():
        print("[INFO] .env not found; copy .env.example to .env and configure your own API credentials (never overwriting an existing .env).")

    if not (ROOT / "frontend" / "node_modules").is_dir():
        npm_bin = _npm_bin()
        print("[STEP 1/3] Installing frontend dependencies...")
        r_npm = subprocess.run([npm_bin, "--prefix", "frontend", "install"], cwd=str(ROOT), check=False)
        if r_npm.returncode != 0:
            return r_npm.returncode
    else:
        print("[STEP 1/3] frontend/node_modules already present.")

    print("[STEP 2/3] Ensuring Alembic DB migrations are up to date (preserving existing records)...")
    alembic_res = subprocess.run(
        [str(venv_py), "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        cwd=str(ROOT),
        check=False,
    )
    if alembic_res.returncode != 0:
        print("[ERROR] Alembic migration check failed.")
        return alembic_res.returncode

    # Bootstrap initial catalogue (123 items), simulated buyers (30), and demo accounts ONLY if empty
    db_ok, db_msg = _check_database()
    if db_ok and "catalogue=0" in db_msg:
        print("[STEP 2b/3] Empty catalogue detected; seeding roles, 123 catalogue items, and 30 simulated buyers...")
        subprocess.run([str(venv_py), "-m", "backend.scripts.seed_initial_data"], cwd=str(ROOT), check=False)
        subprocess.run([str(venv_py), "-m", "backend.scripts.seed_demo"], cwd=str(ROOT), check=False)

    print("[STEP 3/3] Building React production bundle (frontend/dist)...")
    npm_bin = _npm_bin()
    build_res = subprocess.run([npm_bin, "--prefix", "frontend", "run", "build"], cwd=str(ROOT), check=False)
    if build_res.returncode != 0:
        print("[ERROR] Frontend build failed.")
        return build_res.returncode

    print("[OK] Setup complete. Run check_weaveid.bat or start_weaveid.bat next.")
    return 0


def _local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def start_servers(args: list[str]) -> int:
    dev_mode = "--dev" in args
    lan_mode = "--lan" in args
    open_browser = "--no-browser" not in args

    venv_py = _venv_python()
    if not venv_py.is_file():
        print(f"[ERROR] Missing virtualenv Python at {venv_py}. Run setup_weaveid.bat.")
        return 1

    env_status, env_warnings = _read_env_keys()
    for w in env_warnings:
        print(f"[WARNING] {w}")
    missing_req = [k for k in REQUIRED_ENV_KEYS if not env_status.get(k)]
    if missing_req:
        print(f"[WARNING] Missing .env values (redacted): {', '.join(missing_req)} — Lyzr cloud AI calls will report offline until set.")
    else:
        print("[OK] Required environment variables detected in .env (secrets redacted).")

    db_ok, db_msg = _check_database()
    if not db_ok:
        print(f"[ERROR] SQLite database check failed: {db_msg}")
        return 1
    print(f"[OK] Database ready ({db_msg}).")

    dist_index = ROOT / "frontend" / "dist" / "index.html"
    if not dev_mode and not dist_index.is_file():
        print("[INFO] Production build not found; building frontend/dist first...")
        npm_bin = _npm_bin()
        b_res = subprocess.run([npm_bin, "--prefix", "frontend", "run", "build"], cwd=str(ROOT), check=False)
        if b_res.returncode != 0:
            print("[ERROR] Frontend production build failed.")
            return 1

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    pids: dict[str, int] = {}
    if PID_FILE.is_file():
        try:
            pids = json.loads(PID_FILE.read_text(encoding="utf-8"))
        except Exception:
            pids = {}

    bind_host = "0.0.0.0" if lan_mode else "127.0.0.1"
    env = os.environ.copy()
    if lan_mode:
        lan_ip = _local_ip()
        extra_origins = f"http://{lan_ip}:8000,http://{lan_ip}:5173"
        existing_cors = env.get("CORS_ORIGINS", "")
        env["CORS_ORIGINS"] = f"{existing_cors},{extra_origins}".strip(",")
        print(f"[LAN MODE] Binding {bind_host} with restricted CORS including http://{lan_ip}:8000")
        print("[NOTE] Browsers block WebRTC microphone & camera over plain HTTP on non-localhost IPs; use HTTPS for LAN audio/camera.")

    popen_kwargs: dict = {}
    if os.name == "nt":
        popen_kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        )
    else:
        popen_kwargs["start_new_session"] = True

    if _is_listening("http://127.0.0.1:8000/health"):
        print("[INFO] WeaveID backend already listening on port 8000.")
    else:
        b_log = (LOG_DIR / "backend.log").open("ab")
        p_back = subprocess.Popen(
            [str(venv_py), "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", bind_host, "--port", "8000"],
            cwd=str(ROOT),
            env=env,
            stdout=b_log,
            stderr=subprocess.STDOUT,
            **popen_kwargs,
        )
        pids["backend_pid"] = p_back.pid

    if dev_mode:
        if _is_listening("http://127.0.0.1:5173/"):
            print("[INFO] Vite frontend already listening on port 5173.")
        else:
            npm_bin = _npm_bin()
            f_log = (LOG_DIR / "frontend.log").open("ab")
            p_front = subprocess.Popen(
                [npm_bin, "--prefix", "frontend", "run", "dev", "--", "--host", bind_host, "--port", "5173"],
                cwd=str(ROOT),
                env=env,
                stdout=f_log,
                stderr=subprocess.STDOUT,
                **popen_kwargs,
            )
            pids["frontend_pid"] = p_front.pid

    PID_FILE.write_text(json.dumps(pids, indent=2), encoding="utf-8")

    back_ok = False
    ui_ok = False
    target_url = "http://127.0.0.1:5173/" if dev_mode else "http://127.0.0.1:8000/"
    for _ in range(30):
        back_ok = _is_listening("http://127.0.0.1:8000/health")
        ui_ok = _is_listening(target_url)
        if back_ok and ui_ok:
            break
        time.sleep(0.5)

    print("")
    if back_ok and ui_ok:
        mode_label = "Development (Vite :5173 + FastAPI :8000)" if dev_mode else "Unified Production Deployment (:8000)"
        print(f"[OK] WeaveID is ready! Mode: {mode_label}")
        print(f"  Application URL : {target_url}")
        if lan_mode:
            print(f"  LAN Wi-Fi URL   : http://{_local_ip()}:{'5173' if dev_mode else '8000'}/")
        print("  API Health      : http://127.0.0.1:8000/health")
        print("  API Swagger     : http://127.0.0.1:8000/docs")
        print("  Demo Seller     : demo.seller@weaveid.in / DemoSeller!2026")
        print("  Demo Buyer      : demo.buyer@weaveid.in  / DemoBuyer!2026")
        print("  Shutdown        : stop_weaveid.bat")
        if open_browser:
            webbrowser.open(target_url)
        return 0

    print(f"[ERROR] WeaveID failed health verification (backend_ok={back_ok}, ui_ok={ui_ok}). Inspect logs\\backend.log.")
    return 1


def stop_servers() -> int:
    stopped = False
    if PID_FILE.is_file():
        try:
            pids = json.loads(PID_FILE.read_text(encoding="utf-8"))
        except Exception:
            pids = {}
        for label in ("backend_pid", "frontend_pid"):
            pid = pids.get(label)
            if isinstance(pid, int) and pid > 4 and _kill_pid_tree(pid):
                print(f"[STOPPED] {label}={pid}")
                stopped = True
        PID_FILE.unlink(missing_ok=True)

    if os.name == "nt":
        ps_cmd = (
            "foreach ($port in @(8000, 5173)) { "
            "$conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue; "
            "foreach ($c in $conns) { "
            "$p = Get-CimInstance Win32_Process -Filter \"ProcessId = $($c.OwningProcess)\" -ErrorAction SilentlyContinue; "
            "if ($p -and ($p.CommandLine -match 'app\\.main:app|vite|WeaveID')) { "
            "Write-Output \"$($c.OwningProcess)\" "
            "} } }"
        )
        probe = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=False)
        for line in probe.stdout.splitlines():
            if line.strip().isdigit():
                pid = int(line.strip())
                if _kill_pid_tree(pid):
                    print(f"[STOPPED] WeaveID port listener PID={pid}")
                    stopped = True
    else:
        for port in (8000, 5173):
            probe = subprocess.run(["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], capture_output=True, text=True, check=False)
            for line in probe.stdout.splitlines():
                if line.strip().isdigit():
                    pid = int(line.strip())
                    cmd_res = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True, check=False)
                    if any(tok in cmd_res.stdout for tok in ("app.main:app", "vite", "WeaveID")):
                        if _kill_pid_tree(pid):
                            print(f"[STOPPED] WeaveID port listener PID={pid}")
                            stopped = True

    if not stopped:
        print("[INFO] No active WeaveID processes found on ports 8000 or 5173.")
    return 0


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "start"
    rest = sys.argv[2:]
    if action == "setup":
        sys.exit(setup_project(rest))
    if action == "check":
        sys.exit(check_readiness())
    if action == "stop":
        sys.exit(stop_servers())
    sys.exit(start_servers(rest))
