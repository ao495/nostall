from __future__ import annotations

import json
from pathlib import Path

from no_stall.observation.mini_daemon_v02 import (
    STATE_VERSION,
    build_mini_daemon_state_v02,
    load_mini_daemon_state_v02,
    run_mini_daemon_loop_v02,
    run_mini_daemon_once_v02,
)


def _observer_result(previous_latest_report_path: str | None) -> dict:
    latest = "reports/local_observer_v03.json"
    changed = previous_latest_report_path != latest
    if previous_latest_report_path is None:
        change_summary = f"latest report initialized as {latest}"
    elif changed:
        change_summary = (
            f"latest report changed from {previous_latest_report_path} to {latest}"
        )
    else:
        change_summary = f"latest report unchanged: {latest}"
    return {
        "version": "local_observer_v03",
        "current_status": "Phase 10.3 完全固定済み",
        "latest_report": {"path": latest},
        "change_detected": changed,
        "recommended_action": (
            "refresh handoff_summary" if changed else "keep current handoff_summary"
        ),
        "change_summary": change_summary,
    }


def test_load_missing_state_returns_empty(tmp_path: Path) -> None:
    state = load_mini_daemon_state_v02(tmp_path / "missing.json")
    assert state["version"] == STATE_VERSION
    assert state["previous_latest_report_path"] is None
    assert state["last_observed_at"] is None
    assert state["last_change_detected"] is False


def test_run_once_persists_previous_latest_report(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    state_json = tmp_path / "mini_daemon_state.json"
    row = run_mini_daemon_once_v02(
        log_jsonl=log_jsonl,
        state_json=state_json,
        observer_fn=_observer_result,
    )
    state = json.loads(state_json.read_text(encoding="utf-8"))
    assert row["latest_report"] == "reports/local_observer_v03.json"
    assert state["version"] == STATE_VERSION
    assert state["previous_latest_report_path"] == "reports/local_observer_v03.json"
    assert state["last_change_detected"] is True


def test_restart_uses_persisted_previous_latest_report(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    state_json = tmp_path / "mini_daemon_state.json"
    first = run_mini_daemon_once_v02(
        log_jsonl=log_jsonl,
        state_json=state_json,
        observer_fn=_observer_result,
    )
    second = run_mini_daemon_once_v02(
        log_jsonl=log_jsonl,
        state_json=state_json,
        observer_fn=_observer_result,
    )
    assert first["change_detected"] is True
    assert second["change_detected"] is False
    assert second["recommended_action"] == "keep current handoff_summary"
    lines = log_jsonl.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2


def test_loop_updates_state_each_cycle(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    state_json = tmp_path / "mini_daemon_state.json"
    sleeps: list[float] = []
    rows = run_mini_daemon_loop_v02(
        log_jsonl=log_jsonl,
        state_json=state_json,
        interval_seconds=0.1,
        max_cycles=2,
        observer_fn=_observer_result,
        sleep_fn=sleeps.append,
    )
    assert [row["change_detected"] for row in rows] == [True, False]
    assert sleeps == [0.1]
    state = json.loads(state_json.read_text(encoding="utf-8"))
    assert state["last_change_detected"] is False


def test_build_state_has_minimal_contract() -> None:
    state = build_mini_daemon_state_v02(
        {
            "timestamp": "2026-05-07T00:00:00+00:00",
            "latest_report": "reports/local_observer_v03.json",
            "change_detected": False,
        }
    )
    assert state == {
        "version": STATE_VERSION,
        "previous_latest_report_path": "reports/local_observer_v03.json",
        "last_observed_at": "2026-05-07T00:00:00+00:00",
        "last_change_detected": False,
    }


def test_corrupt_state_falls_back_to_empty(tmp_path: Path) -> None:
    state_json = tmp_path / "mini_daemon_state.json"
    state_json.write_text("{not-json", encoding="utf-8")
    state = load_mini_daemon_state_v02(state_json)
    assert state["previous_latest_report_path"] is None
