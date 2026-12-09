from __future__ import annotations

import json
from pathlib import Path

from no_stall.gate_replay_v01 import (
    read_decision_audit_rows_v01,
    replay_decision_audit_row_v01,
    replay_gate_audit_log_v01,
)


def _row(*, decision: str = "hold", confidence: str = "low") -> dict:
    return {
        "timestamp": "2026-05-09T00:00:00+00:00",
        "signals": {
            "confidence": confidence,
            "stale_handoff": True,
            "recovered_from_log": False,
        },
        "candidates": ["hold", "escalate"],
        "single_decision": decision,
        "decision_trace": ["old trace"],
        "weighted_trace": ["old weighted trace"],
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def test_replay_decision_audit_row_v01_keeps_matching_decision() -> None:
    replayed = replay_decision_audit_row_v01(_row(decision="hold", confidence="low"))
    assert replayed["previous_decision"] == "hold"
    assert replayed["current_decision"] == "hold"
    assert replayed["decision_changed"] is False
    assert replayed["current_decision_trace"] == [
        "confidence=low -> hold",
        "stale_handoff=True -> escalate",
        "priority rule: hold wins over escalate",
    ]


def test_replay_decision_audit_row_v01_detects_changed_decision() -> None:
    replayed = replay_decision_audit_row_v01(_row(decision="allow", confidence="low"))
    assert replayed["previous_decision"] == "allow"
    assert replayed["current_decision"] == "hold"
    assert replayed["decision_changed"] is True


def test_replay_gate_audit_log_v01_reads_jsonl_and_counts_changes(tmp_path: Path) -> None:
    log = tmp_path / "decision_audit.jsonl"
    _write_jsonl(
        log,
        [
            _row(decision="hold", confidence="low"),
            _row(decision="allow", confidence="low"),
        ],
    )
    result = replay_gate_audit_log_v01(log_path=log)
    assert result["version"] == "gate_replay_v01"
    assert result["rows_used"] == 2
    assert result["changed_count"] == 1


def test_read_decision_audit_rows_v01_skips_invalid_lines_and_limits(tmp_path: Path) -> None:
    log = tmp_path / "decision_audit.jsonl"
    log.write_text(
        "{bad-json\n"
        + json.dumps(_row(decision="hold"))
        + "\n"
        + json.dumps(_row(decision="allow"))
        + "\n",
        encoding="utf-8",
    )
    rows = read_decision_audit_rows_v01(log, limit=1)
    assert len(rows) == 1
    assert rows[0]["single_decision"] == "allow"


def test_replay_gate_audit_log_v01_missing_log_returns_empty_result(tmp_path: Path) -> None:
    result = replay_gate_audit_log_v01(log_path=tmp_path / "missing.jsonl")
    assert result["rows_used"] == 0
    assert result["changed_count"] == 0
    assert result["replayed"] == []
