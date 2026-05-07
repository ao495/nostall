from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from no_stall.observation.local_observer_v03 import build_local_observer_v03


DEFAULT_LOG_JSONL = Path("logs/mini_daemon_log.jsonl")

ObserverFn = Callable[[], dict[str, Any]]
SleepFn = Callable[[float], None]


def run_mini_daemon_once_v01(
    *,
    log_jsonl: Path = DEFAULT_LOG_JSONL,
    observer_fn: ObserverFn | None = None,
    previous_latest_report_path: str | None = None,
) -> dict[str, Any]:
    if observer_fn is None:
        observer_result = build_local_observer_v03(
            previous_latest_report_path=previous_latest_report_path,
        )
    else:
        observer_result = observer_fn()
    row = build_mini_daemon_log_row_v01(observer_result)
    append_mini_daemon_log_v01(log_jsonl, row)
    return row


def run_mini_daemon_loop_v01(
    *,
    log_jsonl: Path = DEFAULT_LOG_JSONL,
    interval_seconds: float = 60.0,
    max_cycles: int = 1,
    observer_fn: ObserverFn | None = None,
    sleep_fn: SleepFn = time.sleep,
) -> list[dict[str, Any]]:
    if max_cycles < 1:
        return []

    rows: list[dict[str, Any]] = []
    previous_latest_report_path: str | None = None
    for index in range(max_cycles):
        row = run_mini_daemon_once_v01(
            log_jsonl=log_jsonl,
            observer_fn=observer_fn,
            previous_latest_report_path=previous_latest_report_path,
        )
        rows.append(row)
        latest_report = row.get("latest_report")
        previous_latest_report_path = str(latest_report) if latest_report else None
        if index + 1 < max_cycles:
            sleep_fn(interval_seconds)
    return rows


def build_mini_daemon_log_row_v01(observer_result: dict[str, Any]) -> dict[str, Any]:
    latest_report = observer_result.get("latest_report")
    latest_report_path = None
    if isinstance(latest_report, dict):
        latest_report_path = latest_report.get("path")

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "observer_version": observer_result.get("version"),
        "current_status": observer_result.get("current_status"),
        "latest_report": latest_report_path,
        "change_detected": bool(observer_result.get("change_detected")),
        "recommended_action": observer_result.get("recommended_action"),
        "change_summary": observer_result.get("change_summary"),
    }


def append_mini_daemon_log_v01(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
        fp.write("\n")
