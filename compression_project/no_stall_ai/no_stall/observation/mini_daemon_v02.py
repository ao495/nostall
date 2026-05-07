from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from no_stall.observation.local_observer_v03 import build_local_observer_v03
from no_stall.observation.mini_daemon_v01 import (
    DEFAULT_LOG_JSONL,
    append_mini_daemon_log_v01,
    build_mini_daemon_log_row_v01,
)


DEFAULT_STATE_JSON = Path("temp/mini_daemon_state_v01.json")
STATE_VERSION = "mini_daemon_state_v01"

ObserverFn = Callable[[str | None], dict[str, Any]]
SleepFn = Callable[[float], None]


def run_mini_daemon_once_v02(
    *,
    log_jsonl: Path = DEFAULT_LOG_JSONL,
    state_json: Path = DEFAULT_STATE_JSON,
    observer_fn: ObserverFn | None = None,
) -> dict[str, Any]:
    state = load_mini_daemon_state_v02(state_json)
    previous_latest = state.get("previous_latest_report_path")
    if observer_fn is None:
        observer_result = build_local_observer_v03(
            previous_latest_report_path=_as_optional_str(previous_latest),
        )
    else:
        observer_result = observer_fn(_as_optional_str(previous_latest))

    row = build_mini_daemon_log_row_v01(observer_result)
    append_mini_daemon_log_v01(log_jsonl, row)
    next_state = build_mini_daemon_state_v02(row)
    save_mini_daemon_state_v02(state_json, next_state)
    return row


def run_mini_daemon_loop_v02(
    *,
    log_jsonl: Path = DEFAULT_LOG_JSONL,
    state_json: Path = DEFAULT_STATE_JSON,
    interval_seconds: float = 60.0,
    max_cycles: int = 1,
    observer_fn: ObserverFn | None = None,
    sleep_fn: SleepFn = time.sleep,
) -> list[dict[str, Any]]:
    if max_cycles < 1:
        return []

    rows: list[dict[str, Any]] = []
    for index in range(max_cycles):
        rows.append(
            run_mini_daemon_once_v02(
                log_jsonl=log_jsonl,
                state_json=state_json,
                observer_fn=observer_fn,
            )
        )
        if index + 1 < max_cycles:
            sleep_fn(interval_seconds)
    return rows


def load_mini_daemon_state_v02(path: Path) -> dict[str, Any]:
    if not path.exists():
        return empty_mini_daemon_state_v02()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return empty_mini_daemon_state_v02()
    if not isinstance(data, dict):
        return empty_mini_daemon_state_v02()
    if data.get("version") != STATE_VERSION:
        data["version"] = STATE_VERSION
    return data


def save_mini_daemon_state_v02(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_mini_daemon_state_v02(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "version": STATE_VERSION,
        "previous_latest_report_path": row.get("latest_report"),
        "last_observed_at": row.get("timestamp") or datetime.now(timezone.utc).isoformat(),
        "last_change_detected": bool(row.get("change_detected")),
    }


def empty_mini_daemon_state_v02() -> dict[str, Any]:
    return {
        "version": STATE_VERSION,
        "previous_latest_report_path": None,
        "last_observed_at": None,
        "last_change_detected": False,
    }


def _as_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
