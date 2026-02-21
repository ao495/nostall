"""One-click launcher for the NoStall AI demo bundle."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = ROOT / "demo"
VENV_DIR = DEMO_DIR / ".venv"
REQUIREMENTS = DEMO_DIR / "requirements-demo.txt"
SETUP_MARKER = DEMO_DIR / ".setup-complete"
SERVER_URL = "http://127.0.0.1:8000/"
DASHBOARD_URL = "http://127.0.0.1:8501/"


class DemoError(RuntimeError):
    """Raised when the demo launcher cannot prepare the environment."""


def _log(message: str) -> None:
    print(f"[NoStall Demo] {message}")


def _get_venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def _run_and_check(cmd: Iterable[str], *, cwd: Path | None = None) -> None:
    _log("Running: " + " ".join(cmd))
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except subprocess.CalledProcessError as exc:
        raise DemoError(f"Command failed: {' '.join(cmd)}") from exc


def _ensure_venv() -> None:
    if VENV_DIR.exists():
        return
    _log("Creating isolated demo environment (.venv)...")
    _run_and_check([sys.executable, "-m", "venv", str(VENV_DIR)])


def _ensure_dependencies() -> None:
    if SETUP_MARKER.exists():
        return
    python = _get_venv_python()
    _log("Installing demo dependencies (this may take a few minutes)...")
    _run_and_check([str(python), "-m", "pip", "install", "--upgrade", "pip"])
    _run_and_check([str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)])
    _run_and_check([str(python), "-m", "pip", "install", "-e", str(ROOT)])
    SETUP_MARKER.write_text("ready", encoding="utf-8")
    _log("Environment setup complete.")


def _wait_for(url: str, timeout: float = 30.0) -> bool:
    import urllib.request
    import urllib.error

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3):
                return True
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.5)
    return False


def _start_process(cmd: list[str], *, env: dict[str, str]) -> subprocess.Popen:
    _log("Starting: " + " ".join(cmd))
    return subprocess.Popen(cmd, cwd=str(ROOT), env=env)


def _terminate_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    _log("Stopping process: PID=" + str(proc.pid))
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def main() -> int:
    try:
        _ensure_venv()
        _ensure_dependencies()
    except DemoError as exc:
        _log(str(exc))
        _log("Please resolve the issue above and rerun start_demo.py")
        return 1

    python = _get_venv_python()
    base_env = os.environ.copy()
    base_env.setdefault("PYTHONUNBUFFERED", "1")
    base_env.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "0")

    server_cmd = [str(python), "-m", "uvicorn", "no_stall.server:app", "--host", "127.0.0.1", "--port", "8000", "--log-level", "info"]
    dashboard_cmd = [str(python), "-m", "streamlit", "run", str(ROOT / "tools" / "no_stall_dashboard.py"), "--server.port", "8501", "--server.headless", "false"]

    server_proc = _start_process(server_cmd, env=base_env)
    if not _wait_for(SERVER_URL, timeout=30):
        _terminate_process(server_proc)
        _log("Server did not become ready. See console output for details.")
        return 1

    dashboard_proc = _start_process(dashboard_cmd, env=base_env)
    time.sleep(5)
    webbrowser.open(DASHBOARD_URL)

    _log("Demo is running.")
    _log("Server:    " + SERVER_URL)
    _log("Dashboard: " + DASHBOARD_URL)
    _log("Press Ctrl+C to stop both processes.")

    try:
        while True:
            if server_proc.poll() is not None:
                _log("Server stopped unexpectedly.")
                break
            if dashboard_proc.poll() is not None:
                _log("Dashboard process exited.")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        _log("Shutting down demo...")

    _terminate_process(dashboard_proc)
    _terminate_process(server_proc)
    _log("Demo stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
