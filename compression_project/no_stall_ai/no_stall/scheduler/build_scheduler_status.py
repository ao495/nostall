from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_OUTPUT_PATH = Path("no_stall/scheduler/scheduler_status.json")


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _safe_str(v: Any, default: str = "") -> str:
    if v is None:
        return default
    return str(v)


def _query_tasks() -> List[Dict[str, Any]]:
    cmd = (
        "Get-ScheduledTask -TaskName 'NoStall_*' | "
        "ForEach-Object { "
        "$i = Get-ScheduledTaskInfo -TaskName $_.TaskName; "
        "[PSCustomObject]@{ "
        "name=$_.TaskName; "
        "last_result=$i.LastTaskResult; "
        "last_run_time=$i.LastRunTime; "
        "next_run_time=$i.NextRunTime "
        "} } | ConvertTo-Json -Depth 3"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        return []
    raw = proc.stdout.strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    return []


def _read_snapshot(path: Path) -> List[Dict[str, Any]]:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(obj, dict):
        return [obj]
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    return []


def build_scheduler_status(
    *,
    output_json: Path | None = None,
    snapshot_json: Path | None = None,
) -> Path:
    rows = _read_snapshot(snapshot_json) if snapshot_json else _query_tasks()

    tasks: List[Dict[str, Any]] = []
    success = 0
    failed = 0
    for r in rows:
        name = _safe_str(r.get("name", ""))
        last_result = _safe_int(r.get("last_result"), 0)
        last_run_time = _safe_str(r.get("last_run_time", ""))
        next_run_time = _safe_str(r.get("next_run_time", ""))
        status = "success" if last_result == 0 else "failed"
        if status == "success":
            success += 1
        else:
            failed += 1
        tasks.append(
            {
                "name": name,
                "last_result": last_result,
                "last_run_time": last_run_time,
                "next_run_time": next_run_time,
                "status": status,
            }
        )

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tasks": tasks,
        "summary": {
            "total": len(tasks),
            "success": success,
            "failed": failed,
        },
    }

    out = output_json or DEFAULT_OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Build Scheduler OS status snapshot.")
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--snapshot-json", default="")
    args = p.parse_args()
    out = build_scheduler_status(
        output_json=Path(args.output_json),
        snapshot_json=Path(args.snapshot_json) if args.snapshot_json else None,
    )
    print(f"scheduler_status={out}")


if __name__ == "__main__":
    main()

