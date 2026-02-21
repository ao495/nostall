"""
NoStall AutoCycle
=================

This script monitors the shared bus used by Flux Pro and NoStall
(`reports/shared_bus.json`) and triggers automatic recovery runs when
conditions indicate a stalled or failed pipeline.  The auto cycle
checks the most recent status and timestamp in the bus; if the status
is ``error`` or the last update is older than a threshold (10
minutes by default), it will execute the Flux Agent to rerun all
phases and log the outcome.  After each run, results are forwarded
to NoStall via ``send_report_to_nostall`` and a success marker is
added to the bus.

Usage examples::

    # Run continuously with a 10 second interval
    python nostall_auto_cycle.py --interval 10

    # Run once and exit
    python nostall_auto_cycle.py --once

The script writes a CSV log of auto‑cycle actions to
``reports/auto_cycle_log.csv`` and prints status messages prefixed
with ``[AutoCycle]`` to standard output.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path


def get_project_root() -> Path:
    """Return the root directory of the compression project.

    The auto cycle script lives in ``flux_pro/agent_app``.  The project
    root is therefore two parents up from this file (the directory
    containing ``flux_pro``).  This helper computes that location
    relative to this file.
    """
    return Path(__file__).resolve().parents[2]


def load_bus_entries(bus_path: Path) -> list[dict]:
    """Load the shared bus JSON file and return a list of entries.

    If the file does not exist or contains invalid JSON, an empty list
    is returned.  The expected format is a list of dicts.
    """
    if not bus_path.exists():
        return []
    try:
        with bus_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def append_bus_entry(bus_path: Path, entry: dict) -> None:
    """Append a new entry to the shared bus.

    The bus file is stored as a JSON list.  If the file does not
    exist, it will be created with a list containing the entry.  If the
    file exists but contains invalid JSON, it will be overwritten with
    a list containing only the new entry.
    """
    data: list[dict] = []
    if bus_path.exists():
        try:
            with bus_path.open("r", encoding="utf-8") as f:
                existing = json.load(f)
                if isinstance(existing, list):
                    data = existing
        except Exception:
            data = []
    data.append(entry)
    bus_path.parent.mkdir(parents=True, exist_ok=True)
    with bus_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def log_auto_cycle(action_log: Path, action: str, result: str, elapsed: float) -> None:
    """Append a row to the auto cycle CSV log.

    The CSV has columns: timestamp, action, result, elapsed_time.
    Creates the log file with headers if it does not already exist.
    """
    header = ["timestamp", "action", "result", "elapsed_time"]
    write_header = not action_log.exists()
    action_log.parent.mkdir(parents=True, exist_ok=True)
    with action_log.open("a", newline="", encoding="utf-8") as f:
        if write_header:
            f.write(",".join(header) + "\n")
        f.write(
            f"{datetime.utcnow().isoformat()},{action},{result},{elapsed:.2f}\n"
        )


def run_flux_agent(project_root: Path) -> bool:
    """Execute the Flux Agent to run all phases and return success status.

    This invokes ``python flux_agent.py --task all`` in a subprocess
    with the current working directory set to the project root.  The
    return value is True if the subprocess exit code is 0, False
    otherwise.
    """
    agent_path = project_root / "flux_pro" / "agent_app" / "flux_agent.py"
    if not agent_path.exists():
        print("[AutoCycle ERROR] flux_agent.py not found at", agent_path)
        return False
    cmd = [sys.executable, str(agent_path), "--task", "all"]
    try:
        start = time.perf_counter()
        result = subprocess.run(
            cmd,
            cwd=project_root,
            env=os.environ.copy(),
            stdin=subprocess.DEVNULL,
            stdout=sys.stdout,
            stderr=sys.stderr,
            check=False,
        )
        elapsed = time.perf_counter() - start
        success = result.returncode == 0
        print(
            f"[AutoCycle] Flux Agent execution {'succeeded' if success else 'failed'} in {elapsed:.2f}s"
        )
        return success
    except Exception as e:
        print(f"[AutoCycle ERROR] Exception while running Flux Agent: {e}")
        return False


def send_report_to_nostall(project_root: Path, bus_filename: str) -> None:
    """Delegate summary and recovery report sending to NoStall.

    Imports ``nostall_core`` dynamically and calls
    ``send_report_to_nostall`` with ``base_dir`` set to the project
    root and ``bus_filename`` set to the provided relative path.
    """
    sys.path.append(str(project_root))
    try:
        import nostall_core  # type: ignore
        nostall_core.send_report_to_nostall(
            base_dir=project_root,
            bus_filename=bus_filename,
        )
    except Exception as e:
        print(f"[AutoCycle ERROR] Failed to send report to NoStall: {e}")


def should_trigger_recovery(entries: list[dict], now: datetime) -> bool:
    """Determine whether a recovery run should be triggered.

    A recovery is needed if the latest entry has ``status`` equal to
    ``error`` or if the latest timestamp is older than 10 minutes.
    If there are no entries, a recovery is also triggered.
    """
    if not entries:
        return True
    last = entries[-1]
    status = last.get("status")
    timestamp_str = last.get("timestamp")
    # If status is explicitly error
    if isinstance(status, str) and status.lower().startswith("error"):
        return True
    # If timestamp exists and is parseable
    if isinstance(timestamp_str, str):
        try:
            # Attempt to parse ISO format
            ts = datetime.fromisoformat(timestamp_str)
            if now - ts > timedelta(minutes=10):
                return True
        except Exception:
            return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="NoStall AutoCycle: monitor shared bus and auto‑recover")
    parser.add_argument(
        "--interval",
        type=float,
        default=10.0,
        help="Polling interval in seconds (default: 10)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run the check once and exit"
    )
    args = parser.parse_args()

    project_root = get_project_root()
    # Paths relative to project root
    flux_pro_dir = project_root / "flux_pro"
    reports_dir = flux_pro_dir / "reports"
    bus_path = reports_dir / "shared_bus.json"
    log_path = reports_dir / "auto_cycle_log.csv"
    bus_filename_for_nostall = "flux_pro/reports/shared_bus.json"

    print(f"[AutoCycle] Monitoring {bus_path} every {args.interval} seconds...")

    while True:
        try:
            # Load bus entries and determine if recovery is needed
            entries = load_bus_entries(bus_path)
            now = datetime.utcnow()
            if should_trigger_recovery(entries, now):
                print("[AutoCycle] Triggering auto recovery run...")
                start_time = time.perf_counter()
                success = run_flux_agent(project_root)
                elapsed_time = time.perf_counter() - start_time
                result_str = "success" if success else "failure"
                # Log to auto cycle CSV
                log_auto_cycle(log_path, "recovery", result_str, elapsed_time)
                # Forward report to NoStall and add success marker to bus if successful
                send_report_to_nostall(project_root, bus_filename_for_nostall)
                if success:
                    append_bus_entry(
                        bus_path,
                        {
                            "timestamp": now.isoformat(),
                            "phase": "auto_cycle",
                            "status": "auto_recovery_success",
                            "metrics": {},
                        },
                    )
            else:
                print("[AutoCycle] No recovery needed at this time.")
        except Exception as e:
            print(f"[AutoCycle ERROR] Unexpected error: {e}")
        # If once flag is set, break after one iteration
        if args.once:
            break
        # Sleep for the specified interval
        try:
            time.sleep(args.interval)
        except KeyboardInterrupt:
            print("[AutoCycle] Keyboard interrupt received, exiting...")
            break


if __name__ == "__main__":
    main()