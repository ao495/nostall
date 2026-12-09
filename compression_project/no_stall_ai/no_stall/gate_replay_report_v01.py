from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from no_stall.gate_replay_v01 import replay_gate_audit_log_v01


def build_gate_replay_report_v01(replay_result: dict[str, Any]) -> dict[str, Any]:
    rows_used = int(replay_result.get("rows_used") or 0)
    changed_count = int(replay_result.get("changed_count") or 0)
    replayed = replay_result.get("replayed") if isinstance(replay_result.get("replayed"), list) else []
    return {
        "version": "gate_replay_report_v01",
        "source": replay_result.get("source"),
        "rows_used": rows_used,
        "changed_count": changed_count,
        "decision_drift_rate": compute_decision_drift_rate_v01(
            rows_used=rows_used,
            changed_count=changed_count,
        ),
        "decision_delta": build_decision_delta_v01(replayed),
        "changed_rows": [row for row in replayed if row.get("decision_changed")],
    }


def build_gate_replay_report_from_log_v01(
    *,
    log_path: Path,
    limit: int | None = None,
) -> dict[str, Any]:
    return build_gate_replay_report_v01(
        replay_gate_audit_log_v01(log_path=log_path, limit=limit)
    )


def compute_decision_drift_rate_v01(*, rows_used: int, changed_count: int) -> float:
    if rows_used <= 0:
        return 0.0
    return round(changed_count / rows_used, 4)


def build_decision_delta_v01(replayed: list[Any]) -> dict[str, int]:
    delta: dict[str, int] = {}
    for row in replayed:
        if not isinstance(row, dict) or not row.get("decision_changed"):
            continue
        previous = str(row.get("previous_decision"))
        current = str(row.get("current_decision"))
        key = f"{previous}->{current}"
        delta[key] = delta.get(key, 0) + 1
    return delta


def render_gate_replay_report_markdown_v01(report: dict[str, Any]) -> str:
    lines = [
        "# gate_replay_report_v01",
        "",
        f"- source: {report.get('source')}",
        f"- rows_used: {report.get('rows_used')}",
        f"- changed_count: {report.get('changed_count')}",
        f"- decision_drift_rate: {report.get('decision_drift_rate')}",
        "",
        "## Decision Delta",
        "",
    ]
    delta = report.get("decision_delta") if isinstance(report.get("decision_delta"), dict) else {}
    if not delta:
        lines.append("- none")
    else:
        for key, count in sorted(delta.items()):
            lines.append(f"- {key}: {count}")
    lines.append("")
    return "\n".join(lines)


def write_gate_replay_report_outputs_v01(
    report: dict[str, Any],
    *,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> None:
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if out_md:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_gate_replay_report_markdown_v01(report), encoding="utf-8")
