from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_STATUS_PATH = Path("no_stall/scheduler/scheduler_status.json")
DEFAULT_OUTPUT_PATH = Path("no_stall/scheduler/scheduler_heal_result.json")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today_utc() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _parse_simulated(simulated_results_json: Path | None) -> Dict[str, int]:
    if not simulated_results_json:
        return {}
    data = _read_json(simulated_results_json)
    out: Dict[str, int] = {}
    raw = data.get("task_results", {})
    if isinstance(raw, dict):
        for k, v in raw.items():
            try:
                out[str(k)] = int(v)
            except (TypeError, ValueError):
                continue
    return out


def _retry_task(task_name: str) -> int:
    cmd = f"Start-ScheduledTask -TaskName '{task_name}'"
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        return 1
    # Taskの反映に少し時間が掛かるケースに備えて即時クエリ。
    info_cmd = (
        f"$i = Get-ScheduledTaskInfo -TaskName '{task_name}'; "
        "[PSCustomObject]@{ last_result=$i.LastTaskResult } | ConvertTo-Json -Depth 2"
    )
    info = subprocess.run(
        ["powershell", "-NoProfile", "-Command", info_cmd],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if info.returncode != 0:
        return 1
    raw = info.stdout.strip()
    if not raw:
        return 1
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return 1
    if isinstance(obj, dict):
        try:
            return int(obj.get("last_result", 1))
        except (TypeError, ValueError):
            return 1
    return 1


def run_scheduler_self_heal(
    *,
    status_json: Path | None = None,
    output_json: Path | None = None,
    dry_run: bool = False,
    simulated_results_json: Path | None = None,
    max_retries_per_task: int = 1,
) -> Path:
    status_path = status_json or DEFAULT_STATUS_PATH
    out = output_json or DEFAULT_OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)

    status = _read_json(status_path)
    old = _read_json(out)
    today = _today_utc()
    old_log = old.get("attempt_log", [])
    if not isinstance(old_log, list):
        old_log = []

    max_retry = max(1, int(max_retries_per_task))
    already_retried_today_count: Dict[str, int] = {}
    for x in old_log:
        if not isinstance(x, dict):
            continue
        if str(x.get("date", "")) != today:
            continue
        task = str(x.get("task", ""))
        if not task:
            continue
        # backward compatible: old rows have no count -> 1回扱い
        c = int(x.get("count", 1) or 1)
        already_retried_today_count[task] = already_retried_today_count.get(task, 0) + max(1, c)

    tasks = status.get("tasks", [])
    if not isinstance(tasks, list):
        tasks = []

    failed_tasks: List[str] = []
    for t in tasks:
        if not isinstance(t, dict):
            continue
        if str(t.get("status", "")).lower() == "failed":
            failed_tasks.append(str(t.get("name", "")))

    simulated = _parse_simulated(simulated_results_json)

    retries: List[Dict[str, Any]] = []
    attempt_log = list(old_log)
    skipped_today = 0
    retry_success = 0
    retry_failed = 0

    for task_name in failed_tasks:
        if not task_name:
            continue
        already = int(already_retried_today_count.get(task_name, 0))
        if already >= max_retry:
            skipped_today += 1
            continue

        if dry_run:
            retry_result = 0
        elif task_name in simulated:
            retry_result = simulated[task_name]
        else:
            retry_result = _retry_task(task_name)

        retry_status = "success" if int(retry_result) == 0 else "failed"
        if retry_status == "success":
            retry_success += 1
        else:
            retry_failed += 1

        row = {
            "task": task_name,
            "initial_status": "failed",
            "retry_status": retry_status,
            "retry_result": int(retry_result),
            "timestamp": _utc_now_iso(),
        }
        retries.append(row)
        attempt_log.append({"task": task_name, "date": today, "count": 1})
        already_retried_today_count[task_name] = already + 1

    payload = {
        "timestamp": _utc_now_iso(),
        "mode": "dry_run" if dry_run else "active",
        "retry_attempts": retries,
        "summary": {
            "failed_total": len(failed_tasks),
            "retried": len(retries),
            "retry_success": retry_success,
            "retry_failed": retry_failed,
            "skipped_already_retried_today": skipped_today,
            "max_retries_per_task": max_retry,
        },
        "attempt_log": attempt_log[-2000:],
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Annotate latest scheduler decision with heal retry summary for feedback
    try:
        decision_path = Path("no_stall/scheduler/evolution_control_decision.json")
        if decision_path.exists():
            dec = _read_json(decision_path)
            signals = dec.get("signals", {}) if isinstance(dec.get("signals"), dict) else {}
            signals["applied_heal_actions"] = payload.get("retry_attempts", [])
            dec["signals"] = signals
            decision_path.write_text(json.dumps(dec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Run Scheduler OS self-heal (1 retry/task/day).")
    p.add_argument("--status-json", default=str(DEFAULT_STATUS_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--dry-run", action="store_true")
    p.add_argument(
        "--simulated-results-json",
        default="",
        help="Test helper: JSON with { task_results: {TaskName: LastTaskResultInt} }.",
    )
    p.add_argument("--max-retries-per-task", type=int, default=1)
    args = p.parse_args()
    out = run_scheduler_self_heal(
        status_json=Path(args.status_json),
        output_json=Path(args.output_json),
        dry_run=bool(args.dry_run),
        simulated_results_json=Path(args.simulated_results_json) if args.simulated_results_json else None,
        max_retries_per_task=max(1, int(args.max_retries_per_task)),
    )
    print(f"scheduler_heal_result={out}")


if __name__ == "__main__":
    main()
