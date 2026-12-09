from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_rule_change_review_report_v01(
    *,
    replay_report: dict[str, Any],
    evaluator_result: dict[str, Any],
    recommendation_result: dict[str, Any],
) -> dict[str, Any]:
    return {
        "version": "rule_change_review_report_v01",
        "source": replay_report.get("source"),
        "drift_summary": {
            "rows_used": int(replay_report.get("rows_used") or 0),
            "changed_count": int(replay_report.get("changed_count") or 0),
            "decision_drift_rate": float(replay_report.get("decision_drift_rate") or 0.0),
            "decision_delta": replay_report.get("decision_delta") or {},
        },
        "changed_rows_summary": build_changed_rows_summary_v01(replay_report),
        "evaluation": {
            "safe_rule_change": bool(evaluator_result.get("safe_rule_change")),
            "drift_assessment": evaluator_result.get("drift_assessment"),
            "evaluation_reason": evaluator_result.get("evaluation_reason"),
            "thresholds": evaluator_result.get("thresholds") or {},
        },
        "recommendation": {
            "recommendation": recommendation_result.get("recommendation"),
            "recommendation_reason": recommendation_result.get("recommendation_reason"),
        },
    }


def build_changed_rows_summary_v01(replay_report: dict[str, Any]) -> list[dict[str, Any]]:
    changed_rows = replay_report.get("changed_rows")
    if not isinstance(changed_rows, list):
        return []

    summary: list[dict[str, Any]] = []
    for row in changed_rows:
        if not isinstance(row, dict):
            continue
        summary.append(
            {
                "previous_decision": row.get("previous_decision"),
                "current_decision": row.get("current_decision"),
                "decision_changed": bool(row.get("decision_changed")),
            }
        )
    return summary


def render_rule_change_review_report_markdown_v01(report: dict[str, Any]) -> str:
    drift = report.get("drift_summary") if isinstance(report.get("drift_summary"), dict) else {}
    evaluation = report.get("evaluation") if isinstance(report.get("evaluation"), dict) else {}
    recommendation = (
        report.get("recommendation") if isinstance(report.get("recommendation"), dict) else {}
    )

    lines = [
        "# rule_change_review_report_v01",
        "",
        f"- source: {report.get('source')}",
        f"- recommendation: {recommendation.get('recommendation')}",
        f"- drift_assessment: {evaluation.get('drift_assessment')}",
        f"- safe_rule_change: {evaluation.get('safe_rule_change')}",
        f"- decision_drift_rate: {drift.get('decision_drift_rate')}",
        f"- changed_count: {drift.get('changed_count')}",
        f"- rows_used: {drift.get('rows_used')}",
        "",
        "## Reason",
        "",
        f"- evaluation: {evaluation.get('evaluation_reason')}",
        f"- recommendation: {recommendation.get('recommendation_reason')}",
        "",
        "## Decision Delta",
        "",
    ]

    delta = drift.get("decision_delta") if isinstance(drift.get("decision_delta"), dict) else {}
    if not delta:
        lines.append("- none")
    else:
        for key, count in sorted(delta.items()):
            lines.append(f"- {key}: {count}")

    lines.append("")
    lines.append("## Changed Rows Summary")
    lines.append("")
    changed_rows = report.get("changed_rows_summary")
    if not isinstance(changed_rows, list) or not changed_rows:
        lines.append("- none")
    else:
        for row in changed_rows:
            previous = row.get("previous_decision")
            current = row.get("current_decision")
            lines.append(f"- {previous} -> {current}")

    lines.append("")
    return "\n".join(lines)


def write_rule_change_review_report_outputs_v01(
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
        out_md.write_text(render_rule_change_review_report_markdown_v01(report), encoding="utf-8")
