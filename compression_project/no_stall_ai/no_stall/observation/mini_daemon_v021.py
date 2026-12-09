from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from no_stall.observation.local_observer_v03 import build_local_observer_v03
from no_stall.observation.mini_daemon_v01 import (
    DEFAULT_LOG_JSONL,
    build_mini_daemon_log_row_v01,
    append_mini_daemon_log_v01,
)
from no_stall.observation.mini_daemon_v02 import DEFAULT_STATE_JSON


STATE_VERSION_V021 = "mini_daemon_state_v02_1"

ObserverFn = Callable[[str | None], dict[str, Any]]
SleepFn = Callable[[float], None]


def run_mini_daemon_once_v021(
    *,
    log_jsonl: Path = DEFAULT_LOG_JSONL,
    state_json: Path = DEFAULT_STATE_JSON,
    observer_fn: ObserverFn | None = None,
) -> dict[str, Any]:
    state = load_mini_daemon_state_v021(state_json, log_jsonl=log_jsonl)
    previous_latest = state.get("previous_latest_report_path")
    if observer_fn is None:
        observer_result = build_local_observer_v03(
            previous_latest_report_path=_as_optional_str_v021(previous_latest),
        )
    else:
        observer_result = observer_fn(_as_optional_str_v021(previous_latest))

    row = build_mini_daemon_log_row_v01(observer_result)
    append_mini_daemon_log_v01(log_jsonl, row)
    save_mini_daemon_state_atomic_v021(state_json, build_mini_daemon_state_v021(row))
    return row


def run_mini_daemon_loop_v021(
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
            run_mini_daemon_once_v021(
                log_jsonl=log_jsonl,
                state_json=state_json,
                observer_fn=observer_fn,
            )
        )
        if index + 1 < max_cycles:
            sleep_fn(interval_seconds)
    return rows


def load_mini_daemon_state_v021(
    path: Path,
    *,
    log_jsonl: Path = DEFAULT_LOG_JSONL,
) -> dict[str, Any]:
    data = read_state_json_v021(path)
    if data is not None and data.get("version") == STATE_VERSION_V021:
        return data
    recovered = recover_mini_daemon_state_from_log_v021(log_jsonl)
    return recovered or empty_mini_daemon_state_v021()


def read_state_json_v021(path: Path) -> dict[str, Any] | None:
    if not path.exists() or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return data if isinstance(data, dict) else None


def save_mini_daemon_state_atomic_v021(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp")
    tmp_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def recover_mini_daemon_state_from_log_v021(path: Path) -> dict[str, Any] | None:
    recovery = read_latest_mini_daemon_log_recovery_v021(path)
    if recovery is None:
        return None
    row, entries_used = recovery
    state = build_mini_daemon_state_v021(row)
    state["recovered_from_log"] = True
    state["recovery_source"] = "mini_daemon_log"
    state["recovery_entries_used"] = entries_used
    return state


def read_latest_mini_daemon_log_row_v021(path: Path) -> dict[str, Any] | None:
    recovery = read_latest_mini_daemon_log_recovery_v021(path)
    if recovery is None:
        return None
    return recovery[0]


def read_latest_mini_daemon_log_recovery_v021(path: Path) -> tuple[dict[str, Any], int] | None:
    if not path.exists() or not path.is_file():
        return None
    latest: dict[str, Any] | None = None
    entries_used = 0
    try:
        with path.open("r", encoding="utf-8") as fp:
            for line in fp:
                raw = line.strip()
                if not raw:
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if isinstance(data, dict):
                    latest = data
                    entries_used += 1
    except OSError:
        return None
    if latest is None:
        return None
    return latest, entries_used


def build_mini_daemon_state_v021(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "version": STATE_VERSION_V021,
        "previous_latest_report_path": row.get("latest_report"),
        "last_observed_at": row.get("timestamp") or datetime.now(timezone.utc).isoformat(),
        "last_change_detected": bool(row.get("change_detected")),
        "recovered_from_log": False,
        "recovery_source": None,
        "recovery_entries_used": 0,
    }


def empty_mini_daemon_state_v021() -> dict[str, Any]:
    return {
        "version": STATE_VERSION_V021,
        "previous_latest_report_path": None,
        "last_observed_at": None,
        "last_change_detected": False,
        "recovered_from_log": False,
        "recovery_source": None,
        "recovery_entries_used": 0,
    }


def _as_optional_str_v021(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
