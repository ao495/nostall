from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from no_stall.decision_audit_log_v01 import DEFAULT_DECISION_AUDIT_LOG
from no_stall.gate_pipeline_v03 import run_gate_pipeline_v03


def replay_gate_audit_log_v01(
    *,
    log_path: Path = DEFAULT_DECISION_AUDIT_LOG,
    limit: int | None = None,
) -> dict[str, Any]:
    rows = read_decision_audit_rows_v01(log_path, limit=limit)
    replayed = [replay_decision_audit_row_v01(row) for row in rows]
    changed = [row for row in replayed if row["decision_changed"]]
    return {
        "version": "gate_replay_v01",
        "source": log_path.as_posix(),
        "rows_used": len(rows),
        "changed_count": len(changed),
        "replayed": replayed,
    }


def replay_decision_audit_row_v01(row: dict[str, Any]) -> dict[str, Any]:
    signals = row.get("signals") if isinstance(row.get("signals"), dict) else {}
    current = run_gate_pipeline_v03(signals)
    previous_decision = row.get("single_decision")
    current_decision = current.get("single_decision")
    return {
        "timestamp": row.get("timestamp"),
        "signals": signals,
        "previous_decision": previous_decision,
        "current_decision": current_decision,
        "decision_changed": previous_decision != current_decision,
        "previous_candidates": row.get("candidates") or [],
        "current_candidates": current.get("candidates") or [],
        "current_decision_trace": current.get("decision_trace") or [],
        "current_weighted_trace": current.get("weighted_trace") or [],
    }


def read_decision_audit_rows_v01(path: Path, *, limit: int | None = None) -> list[dict[str, Any]]:
    if not path.exists() or not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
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
                rows.append(data)
    if limit is None:
        return rows
    return rows[-max(0, int(limit)) :]
