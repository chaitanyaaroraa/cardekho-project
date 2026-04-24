"""One-shot launcher for the CarDekho car-recommendation app.

Run:  python startup.py

Installs requirements, starts the FastAPI backend (port 8000) and the Gradio
frontend (port 7860), streams both processes' logs into this terminal with
[backend]/[frontend] prefixes, and shuts everything down on Ctrl+C.
"""

import atexit
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
REQS = ROOT / "requirements.txt"
ENV_FILE = BACKEND_DIR / ".env"
CSV_FILE = ROOT / "data" / "cars.csv"

BACKEND_PORT = 8000
FRONTEND_PORT = 7860
REQUIRED_PACKAGES = ["fastapi", "uvicorn", "pydantic", "gradio", "requests"]

# ANSI colors — modern terminals (Windows Terminal, VS Code, macOS, Linux) all support these.
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
BLUE = "\033[34m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"

processes: list[subprocess.Popen] = []


def log(msg: str = "", color: str = "") -> None:
    print(f"{color}{msg}{RESET}", flush=True)


def deps_already_installed() -> bool:
    for mod in REQUIRED_PACKAGES:
        try:
            __import__(mod)
        except ImportError:
            return False
    return True


def install_deps() -> None:
    if not REQS.exists():
        log(f"[startup] requirements.txt not found at {REQS} — skipping install.", RED)
        return
    if deps_already_installed():
        log("[startup] All dependencies already installed — skipping pip install.", DIM)
        return
    log("[startup] Installing dependencies from requirements.txt …", BOLD + YELLOW)
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(REQS)],
        cwd=str(ROOT),
    )
    if result.returncode != 0:
        log("[startup] pip install failed — aborting.", RED)
        sys.exit(1)
    log("[startup] Dependencies installed.", GREEN)


def warn_missing_setup() -> None:
    if not CSV_FILE.exists():
        log(f"[startup] WARNING: {CSV_FILE.relative_to(ROOT)} is missing — backend will fail to start.", RED)
    if ENV_FILE.exists():
        try:
            content = ENV_FILE.read_text(encoding="utf-8")
        except Exception:
            content = ""
        if "your_gemini_api_key_here" in content:
            log("[startup] WARNING: backend/.env still has the placeholder GEMINI_API_KEY.", YELLOW)
            log("           AI summary streaming will fail until you set a real key.", YELLOW)
    else:
        log("[startup] WARNING: backend/.env not found — copy .env.example and add your key.", YELLOW)


def stream_output(proc: subprocess.Popen, prefix: str, color: str) -> None:
    assert proc.stdout is not None
    for line in iter(proc.stdout.readline, ""):
        if not line:
            break
        print(f"{color}{prefix}{RESET} {line.rstrip()}", flush=True)
    proc.stdout.close()


def start_process(cmd: list[str], cwd: Path, prefix: str, color: str) -> subprocess.Popen:
    log(f"[startup] Starting {prefix.strip()}: {' '.join(cmd)}", DIM)
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        encoding="utf-8",
        errors="replace",
    )
    processes.append(proc)
    threading.Thread(
        target=stream_output, args=(proc, prefix, color), daemon=True
    ).start()
    return proc


def shutdown(*_args) -> None:
    if not processes:
        return
    log("\n[startup] Shutting down child processes …", YELLOW)
    for p in processes:
        if p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
    deadline = time.time() + 5
    for p in processes:
        try:
            p.wait(timeout=max(0.1, deadline - time.time()))
        except subprocess.TimeoutExpired:
            p.kill()
    processes.clear()
    log("[startup] Done.", GREEN)


def main() -> None:
    # Enable ANSI escapes on Windows consoles
    if os.name == "nt":
        os.system("")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    install_deps()
    warn_missing_setup()

    atexit.register(shutdown)
    signal.signal(signal.SIGINT, lambda *_: (shutdown(), sys.exit(0)))

    backend = start_process(
        [sys.executable, "-m", "uvicorn", "backend:app", "--port", str(BACKEND_PORT)],
        cwd=BACKEND_DIR,
        prefix="[backend] ",
        color=BLUE,
    )

    # Brief pause so the backend's bind-time logs land before the frontend's.
    time.sleep(2)

    frontend = start_process(
        [sys.executable, "frontend.py"],
        cwd=FRONTEND_DIR,
        prefix="[frontend]",
        color=GREEN,
    )

    bar = "═" * 60
    log("")
    log(bar, BOLD)
    log(f"  Backend  (FastAPI):  http://localhost:{BACKEND_PORT}", BOLD + BLUE)
    log(f"  Frontend (Gradio):   http://localhost:{FRONTEND_PORT}", BOLD + GREEN)
    log(bar, BOLD)
    log("Open the frontend URL in your browser. Press Ctrl+C here to stop both.\n", DIM)

    # Wait for either child to exit, then tear everything down
    try:
        while True:
            for name, p in (("backend", backend), ("frontend", frontend)):
                if p.poll() is not None:
                    log(
                        f"[startup] {name} exited (code {p.returncode}) — shutting down.",
                        RED,
                    )
                    shutdown()
                    sys.exit(p.returncode)
            time.sleep(0.5)
    except KeyboardInterrupt:
        shutdown()


if __name__ == "__main__":
    main()
