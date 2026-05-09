from __future__ import annotations

import json
from pathlib import Path

from no_stall.decision_audit_log_v01 import (
    build_decision_audit_row_v01,
    write_decision_audit_entry_v01,
)


def _gate_result() -> dict:
    return {
        "signals": {"confidence": "low", "stale_handoff": True},
        "candidates": ["hold", "escalate"],
        "single_decision": "hold",
        "decision_reason": "hold selected from candidates [hold, escalate]",
        "decision_trace": [
            "confidence=low -> hold",
            "stale_handoff=True -> escalate",
            "priority rule: hold wins over escalate",
        ],
        "priority_trace": ["hold: present", "escalate: present"],
        "weighted_trace": ["confidence=low (0.8) -> strong hold signal"],
    }


def test_build_decision_audit_row_v01_has_minimal_contract() -> None:
    row = build_decision_audit_row_v01(
        gate_result=_gate_result(),
        execution_candidate={"execution_candidate": None},
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert row == {
        "version": "decision_audit_log_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "signals": {"confidence": "low", "stale_handoff": True},
        "candidates": ["hold", "escalate"],
        "single_decision": "hold",
        "decision_reason": "hold selected from candidates [hold, escalate]",
        "decision_trace": [
            "confidence=low -> hold",
            "stale_handoff=True -> escalate",
            "priority rule: hold wins over escalate",
        ],
        "priority_trace": ["hold: present", "escalate: present"],
        "weighted_trace": ["confidence=low (0.8) -> strong hold signal"],
        "execution_candidate": None,
    }


def test_write_decision_audit_entry_v01_appends_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "decision_audit_log.jsonl"
    write_decision_audit_entry_v01(
        gate_result=_gate_result(),
        execution_candidate={"execution_candidate": None},
        log_path=log_path,
        timestamp="2026-05-09T00:00:00+00:00",
    )
    write_decision_audit_entry_v01(
        gate_result={**_gate_result(), "single_decision": "escalate"},
        execution_candidate={"execution_candidate": None},
        log_path=log_path,
        timestamp="2026-05-09T00:01:00+00:00",
    )
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["single_decision"] == "hold"
    assert json.loads(lines[1])["single_decision"] == "escalate"


def test_decision_audit_log_v01_records_candidate_without_execution() -> None:
    row = build_decision_audit_row_v01(
        gate_result={**_gate_result(), "single_decision": "allow"},
        execution_candidate={
            "execution_candidate": {
                "type": "resume_handoff_refresh",
                "reason": "high confidence and no stale signals",
            }
        },
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert row["execution_candidate"] == {
        "type": "resume_handoff_refresh",
        "reason": "high confidence and no stale signals",
    }
    assert "execution_result" not in row
    assert "mutation" not in row
