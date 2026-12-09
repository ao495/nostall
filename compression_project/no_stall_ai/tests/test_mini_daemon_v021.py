from __future__ import annotations

import json
from pathlib import Path

from no_stall.observation.mini_daemon_v021 import (
    STATE_VERSION_V021,
    build_mini_daemon_state_v021,
    load_mini_daemon_state_v021,
    read_latest_mini_daemon_log_row_v021,
    run_mini_daemon_once_v021,
    save_mini_daemon_state_atomic_v021,
)


def _observer_result(previous_latest_report_path: str | None) -> dict:
    latest = "reports/local_observer_v03.json"
    changed = previous_latest_report_path != latest
    return {
        "version": "local_observer_v03",
        "current_status": "Phase 10.3 完全固定済み",
        "latest_report": {"path": latest},
        "change_detected": changed,
        "recommended_action": (
            "refresh handoff_summary" if changed else "keep current handoff_summary"
        ),
        "change_summary": f"latest report checked: {latest}",
    }


def test_atomic_save_writes_state_without_leftover_tmp(tmp_path: Path) -> None:
    state_json = tmp_path / "mini_daemon_state.json"
    state = build_mini_daemon_state_v021(
        {
            "timestamp": "2026-05-07T00:00:00+00:00",
            "latest_report": "reports/local_observer_v03.json",
            "change_detected": False,
        }
    )
    save_mini_daemon_state_atomic_v021(state_json, state)
    loaded = json.loads(state_json.read_text(encoding="utf-8"))
    assert loaded == state
    assert not (tmp_path / "mini_daemon_state.json.tmp").exists()


def test_corrupt_state_recovers_from_latest_log_row(tmp_path: Path) -> None:
    state_json = tmp_path / "mini_daemon_state.json"
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    state_json.write_text("{not-json", encoding="utf-8")
    log_jsonl.write_text(
        json.dumps(
            {
                "timestamp": "2026-05-07T01:00:00+00:00",
                "latest_report": "reports/local_observer_v04.json",
                "change_detected": True,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    state = load_mini_daemon_state_v021(state_json, log_jsonl=log_jsonl)
    assert state["version"] == STATE_VERSION_V021
    assert state["previous_latest_report_path"] == "reports/local_observer_v04.json"
    assert state["last_change_detected"] is True
    assert state["recovered_from_log"] is True
    assert state["recovery_source"] == "mini_daemon_log"
    assert state["recovery_entries_used"] == 1


def test_wrong_version_recovers_from_log_instead_of_migrating(tmp_path: Path) -> None:
    state_json = tmp_path / "mini_daemon_state.json"
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    state_json.write_text(
        json.dumps({"version": "mini_daemon_state_v01", "previous_latest_report_path": "old"}),
        encoding="utf-8",
    )
    log_jsonl.write_text(
        json.dumps(
            {
                "timestamp": "2026-05-07T01:00:00+00:00",
                "latest_report": "reports/from_log.json",
                "change_detected": False,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    state = load_mini_daemon_state_v021(state_json, log_jsonl=log_jsonl)
    assert state["version"] == STATE_VERSION_V021
    assert state["previous_latest_report_path"] == "reports/from_log.json"
    assert state["recovery_entries_used"] == 1


def test_run_once_uses_recovered_state_from_log(tmp_path: Path) -> None:
    state_json = tmp_path / "mini_daemon_state.json"
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    state_json.write_text("{not-json", encoding="utf-8")
    log_jsonl.write_text(
        json.dumps(
            {
                "timestamp": "2026-05-07T01:00:00+00:00",
                "latest_report": "reports/local_observer_v03.json",
                "change_detected": True,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    row = run_mini_daemon_once_v021(
        log_jsonl=log_jsonl,
        state_json=state_json,
        observer_fn=_observer_result,
    )
    assert row["change_detected"] is False
    state = json.loads(state_json.read_text(encoding="utf-8"))
    assert state["version"] == STATE_VERSION_V021
    assert state["last_change_detected"] is False


def test_latest_log_reader_skips_invalid_lines(tmp_path: Path) -> None:
    log_jsonl = tmp_path / "mini_daemon_log.jsonl"
    log_jsonl.write_text(
        "{bad-json\n"
        + json.dumps({"latest_report": "reports/first.json"})
        + "\n"
        + json.dumps({"latest_report": "reports/latest.json"})
        + "\n",
        encoding="utf-8",
    )
    row = read_latest_mini_daemon_log_row_v021(log_jsonl)
    assert row is not None
    assert row["latest_report"] == "reports/latest.json"
