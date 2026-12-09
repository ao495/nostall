from __future__ import annotations

import json
from pathlib import Path

from no_stall.observation.resume_command_v01 import (
    build_resume_command_from_observer_v01,
    build_resume_command_v01,
)


def _row(
    *,
    timestamp: str = "2026-05-07T01:00:00+00:00",
    recommended_action: str = "keep current handoff_summary",
    change_summary: str = "latest report unchanged: reports/local_observer_v01.json",
) -> dict:
    return {
        "timestamp": timestamp,
        "observer_version": "local_observer_v03",
        "current_status": "Phase 10.3 完全固定済み",
        "latest_report": "reports/local_observer_v01.json",
        "change_detected": recommended_action == "refresh handoff_summary",
        "recommended_action": recommended_action,
        "change_summary": change_summary,
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def test_resume_command_restores_latest_daemon_observation(tmp_path: Path) -> None:
    log = tmp_path / "mini_daemon_log.jsonl"
    _write_jsonl(log, [_row()])
    summary = build_resume_command_v01(daemon_log_path=log)
    assert summary["current_status"] == (
        "Resident Layer available. Latest daemon observation restored."
    )
    assert summary["last_observed_at"] == "2026-05-07T01:00:00+00:00"
    assert summary["next_action"] == "Continue from latest handoff summary."


def test_resume_command_no_log_suggests_daemon_once(tmp_path: Path) -> None:
    summary = build_resume_command_v01(daemon_log_path=tmp_path / "missing.jsonl")
    assert summary["current_status"] == "Resident Layer available. No daemon observation log found."
    assert summary["last_observed_at"] is None
    assert summary["next_action"] == "Run mini_daemon_v02 once."


def test_resume_command_refresh_action_when_change_detected(tmp_path: Path) -> None:
    log = tmp_path / "mini_daemon_log.jsonl"
    _write_jsonl(
        log,
        [
            _row(
                recommended_action="refresh handoff_summary",
                change_summary="latest report changed from old to new",
            )
        ],
    )
    summary = build_resume_command_v01(daemon_log_path=log)
    assert summary["next_action"] == "Refresh handoff_summary."
    assert "latest report changed" in summary["resume_summary"]


def test_resume_command_from_observer_keeps_minimal_surface() -> None:
    summary = build_resume_command_from_observer_v01(
        {
            "source": "mini_daemon_log",
            "resume_summary": "latest report unchanged. keep current handoff_summary.",
            "last_observed_at": "2026-05-07T01:00:00+00:00",
            "entries_used": 1,
            "recommended_action": "keep current handoff_summary",
        }
    )
    assert set(summary) == {
        "version",
        "current_status",
        "last_observed_at",
        "next_action",
        "source",
        "resume_summary",
    }
