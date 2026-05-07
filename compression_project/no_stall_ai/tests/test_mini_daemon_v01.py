from __future__ import annotations

import json
from pathlib import Path

from no_stall.observation.mini_daemon_v01 import (
    build_mini_daemon_log_row_v01,
    run_mini_daemon_loop_v01,
    run_mini_daemon_once_v01,
)


def _observer_result(*, change_detected: bool = False) -> dict:
    return {
        "version": "local_observer_v03",
        "current_status": "Phase 10.3 完全固定済み",
        "latest_report": {"path": "reports/local_observer_v01.json"},
        "change_detected": change_detected,
        "recommended_action": (
            "refresh handoff_summary" if change_detected else "keep current handoff_summary"
        ),
        "change_summary": (
            "latest report changed from old to new"
            if change_detected
            else "latest report unchanged: reports/local_observer_v01.json"
        ),
    }


def test_build_log_row_keeps_observer_fields_only() -> None:
    row = build_mini_daemon_log_row_v01(_observer_result(change_detected=True))
    assert row["observer_version"] == "local_observer_v03"
    assert row["latest_report"] == "reports/local_observer_v01.json"
    assert row["change_detected"] is True
    assert row["recommended_action"] == "refresh handoff_summary"
    assert "decision" not in row


def test_run_once_appends_jsonl(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    row = run_mini_daemon_once_v01(
        log_jsonl=log_jsonl,
        observer_fn=lambda: _observer_result(),
    )
    lines = log_jsonl.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    written = json.loads(lines[0])
    assert written["latest_report"] == "reports/local_observer_v01.json"
    assert written["recommended_action"] == row["recommended_action"]


def test_run_once_appends_multiple_calls(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    run_mini_daemon_once_v01(log_jsonl=log_jsonl, observer_fn=lambda: _observer_result())
    run_mini_daemon_once_v01(log_jsonl=log_jsonl, observer_fn=lambda: _observer_result())
    lines = log_jsonl.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2


def test_loop_runs_configured_cycles(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    sleeps: list[float] = []
    rows = run_mini_daemon_loop_v01(
        log_jsonl=log_jsonl,
        interval_seconds=0.25,
        max_cycles=3,
        observer_fn=lambda: _observer_result(),
        sleep_fn=sleeps.append,
    )
    assert len(rows) == 3
    assert sleeps == [0.25, 0.25]
    assert len(log_jsonl.read_text(encoding="utf-8").strip().splitlines()) == 3


def test_loop_passes_previous_latest_between_default_observer_cycles(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    seen_previous: list[str | None] = []

    def observer(previous_latest_report_path: str | None = None) -> dict:
        seen_previous.append(previous_latest_report_path)
        return _observer_result()

    import no_stall.observation.mini_daemon_v01 as daemon

    original = daemon.build_local_observer_v03
    daemon.build_local_observer_v03 = observer
    try:
        rows = run_mini_daemon_loop_v01(
            log_jsonl=log_jsonl,
            interval_seconds=0,
            max_cycles=2,
            sleep_fn=lambda _: None,
        )
    finally:
        daemon.build_local_observer_v03 = original

    assert len(rows) == 2
    assert seen_previous == [None, "reports/local_observer_v01.json"]


def test_loop_zero_cycles_does_not_write(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    rows = run_mini_daemon_loop_v01(
        log_jsonl=log_jsonl,
        max_cycles=0,
        observer_fn=lambda: _observer_result(),
    )
    assert rows == []
    assert not log_jsonl.exists()
