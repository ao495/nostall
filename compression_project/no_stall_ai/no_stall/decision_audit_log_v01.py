from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_DECISION_AUDIT_LOG = Path("logs/decision_audit_log_v01.jsonl")


def build_decision_audit_row_v01(
    *,
    gate_result: dict[str, Any],
    execution_candidate: dict[str, Any] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    candidate = execution_candidate or {}
    return {
        "version": "decision_audit_log_v01",
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "signals": gate_result.get("signals") or {},
        "candidates": gate_result.get("candidates") or [],
        "single_decision": gate_result.get("single_decision"),
        "decision_reason": gate_result.get("decision_reason"),
        "decision_trace": gate_result.get("decision_trace") or [],
        "priority_trace": gate_result.get("priority_trace") or [],
        "weighted_trace": gate_result.get("weighted_trace") or [],
        "execution_candidate": candidate.get("execution_candidate"),
    }


def append_decision_audit_log_v01(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
        fp.write("\n")


def write_decision_audit_entry_v01(
    *,
    gate_result: dict[str, Any],
    execution_candidate: dict[str, Any] | None = None,
    log_path: Path = DEFAULT_DECISION_AUDIT_LOG,
    timestamp: str | None = None,
) -> dict[str, Any]:
    row = build_decision_audit_row_v01(
        gate_result=gate_result,
        execution_candidate=execution_candidate,
        timestamp=timestamp,
    )
    append_decision_audit_log_v01(log_path, row)
    return row
