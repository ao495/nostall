"""
Self-Heal Daemon for NoStall OS.
"""
import json
import subprocess
import time
import traceback
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MEDIA_DIR = BASE_DIR / "media"
SELF_HEAL_DIR = MEDIA_DIR / "self_heal"
HEAL_LOG = SELF_HEAL_DIR / "heal_log.jsonl"
SELF_HEAL_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_PORTS = [5000, 5001, 5002, 5003, 5005, 5006]

def log_event(payload: dict) -> None:
    with HEAL_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")

def run_curl(url: str, method: str = "GET", data: dict = None):
    cmd = ["powershell", "-NoProfile", "-Command", f"Invoke-RestMethod -Uri '{url}' -Method {method}"]
    if data:
        cmd[-1] += f" -Body (ConvertTo-Json {json.dumps(data)})"
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=1)
    if result.returncode == 0 and result.stdout.strip():
        try:
            return json.loads(result.stdout.strip())
        except json.JSONDecodeError:
            return result.stdout.strip()
    return None

def find_base():
    for port in DEFAULT_PORTS:
        url = f"http://127.0.0.1:{port}"
        if run_curl(f"{url}/api/driver_os/latest"):
            return url
    return None

def heal_cycle():
    base = find_base()
    if not base:
        log_event({"ts": time.time(), "status": "mirror_missing"})
        return

    status = run_curl(f"{base}/api/trace_open/status")
    events = run_curl(f"{base}/api/debug/trace_tools/events")
    driver = run_curl(f"{base}/api/driver_os/latest")

    if not status:
        log_event({"ts": time.time(), "status": "trace_status_missing", "base": base})
        return

    if not status.get("config") and status.get("suggest"):
        ok = run_curl(f"{base}/api/trace_open/apply", method="POST", data=status["suggest"])
        log_event({"ts": time.time(), "base": base, "action": "apply_trace_lock", "ok": bool(ok)})
        return

    via = events.get("last", {}).get("via") if isinstance(events, dict) else None
    if via in ("url", None, "contract_fail"):
        log_event({"ts": time.time(), "base": base, "action": "restart_mirror", "via": via})
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Process python | Where-Object { $_.CommandLine -match 'nostall_ui_chat\\.py' } | Stop-Process -Force"],
            capture_output=True,
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"cd '{BASE_DIR}'; Start-Process python -ArgumentList 'nostall_ui_chat.py'"],
            check=False,
        )
        return

    stability = driver.get("stability_final", 1.0) if isinstance(driver, dict) else 1.0
    if stability < 0.60:
        log_event({"ts": time.time(), "base": base, "action": "driver_os_reboot", "stability": stability})

def main():
    while True:
        try:
            heal_cycle()
        except Exception as exc:
            log_event({"ts": time.time(), "error": str(exc), "trace": traceback.format_exc()})
        time.sleep(5)

if __name__ == "__main__":
    main()
