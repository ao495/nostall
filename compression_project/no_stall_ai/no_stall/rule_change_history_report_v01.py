from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_rule_change_history_rows_v01(log_path: Path) -> list[dict[str, Any]]:
    if not log_path.exists():
        return []

    rows: list[dict[str, Any]] = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if isinstance(row, dict):
            rows.append(row)
    return rows


def build_rule_change_history_report_v01(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "version": "rule_change_history_report_v01",
        "rows_used": len(rows),
        "recommendation_frequency": build_recommendation_frequency_v01(rows),
        "drift_assessment_frequency": build_drift_assessment_frequency_v01(rows),
        "drift_trend": build_drift_trend_v01(rows),
        "version_comparison": build_version_comparison_v01(rows),
    }


def build_rule_change_history_report_from_log_v01(log_path: Path) -> dict[str, Any]:
    return build_rule_change_history_report_v01(load_rule_change_history_rows_v01(log_path))


def build_recommendation_frequency_v01(rows: list[dict[str, Any]]) -> dict[str, int]:
    frequency: dict[str, int] = {}
    for row in rows:
        recommendation = row.get("recommendation")
        if not isinstance(recommendation, dict):
            continue
        value = str(recommendation.get("recommendation") or "unknown")
        frequency[value] = frequency.get(value, 0) + 1
    return frequency


def build_drift_assessment_frequency_v01(rows: list[dict[str, Any]]) -> dict[str, int]:
    frequency: dict[str, int] = {}
    for row in rows:
        evaluation = row.get("evaluation")
        if not isinstance(evaluation, dict):
            continue
        value = str(evaluation.get("drift_assessment") or "unknown")
        frequency[value] = frequency.get(value, 0) + 1
    return frequency


def build_drift_trend_v01(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    trend: list[dict[str, Any]] = []
    for row in rows:
        drift = row.get("drift_summary")
        if not isinstance(drift, dict):
            continue
        trend.append(
            {
                "timestamp": row.get("timestamp"),
                "version_tag": row.get("version_tag"),
                "decision_drift_rate": float(drift.get("decision_drift_rate") or 0.0),
                "changed_count": int(drift.get("changed_count") or 0),
                "rows_used": int(drift.get("rows_used") or 0),
            }
        )
    return trend


def build_version_comparison_v01(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    comparison: dict[str, dict[str, Any]] = {}
    for row in rows:
        version_tag = str(row.get("version_tag") or "unknown")
        bucket = comparison.setdefault(
            version_tag,
            {
                "count": 0,
                "average_decision_drift_rate": 0.0,
                "recommendation_frequency": {},
                "drift_assessment_frequency": {},
            },
        )
        bucket["count"] += 1

        drift = row.get("drift_summary") if isinstance(row.get("drift_summary"), dict) else {}
        drift_total = bucket.get("_drift_total", 0.0) + float(
            drift.get("decision_drift_rate") or 0.0
        )
        bucket["_drift_total"] = drift_total
        bucket["average_decision_drift_rate"] = round(drift_total / bucket["count"], 4)

        recommendation = row.get("recommendation")
        if isinstance(recommendation, dict):
            value = str(recommendation.get("recommendation") or "unknown")
            freq = bucket["recommendation_frequency"]
            freq[value] = freq.get(value, 0) + 1

        evaluation = row.get("evaluation")
        if isinstance(evaluation, dict):
            value = str(evaluation.get("drift_assessment") or "unknown")
            freq = bucket["drift_assessment_frequency"]
            freq[value] = freq.get(value, 0) + 1

    for bucket in comparison.values():
        bucket.pop("_drift_total", None)
    return comparison


def render_rule_change_history_report_markdown_v01(report: dict[str, Any]) -> str:
    lines = [
        "# rule_change_history_report_v01",
        "",
        f"- rows_used: {report.get('rows_used')}",
        "",
        "## Recommendation Frequency",
        "",
    ]
    _append_frequency_lines(lines, report.get("recommendation_frequency"))
    lines.extend(["", "## Drift Assessment Frequency", ""])
    _append_frequency_lines(lines, report.get("drift_assessment_frequency"))
    lines.extend(["", "## Drift Trend", ""])
    trend = report.get("drift_trend") if isinstance(report.get("drift_trend"), list) else []
    if not trend:
        lines.append("- none")
    else:
        for item in trend:
            lines.append(
                "- "
                f"{item.get('version_tag')} "
                f"rate={item.get('decision_drift_rate')} "
                f"changed={item.get('changed_count')}/{item.get('rows_used')}"
            )
    lines.extend(["", "## Version Comparison", ""])
    comparison = (
        report.get("version_comparison")
        if isinstance(report.get("version_comparison"), dict)
        else {}
    )
    if not comparison:
        lines.append("- none")
    else:
        for version_tag, data in sorted(comparison.items()):
            lines.append(
                "- "
                f"{version_tag}: count={data.get('count')}, "
                f"avg_drift={data.get('average_decision_drift_rate')}"
            )
    lines.append("")
    return "\n".join(lines)


def _append_frequency_lines(lines: list[str], frequency: Any) -> None:
    if not isinstance(frequency, dict) or not frequency:
        lines.append("- none")
        return
    for key, count in sorted(frequency.items()):
        lines.append(f"- {key}: {count}")


def write_rule_change_history_report_outputs_v01(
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
        out_md.write_text(render_rule_change_history_report_markdown_v01(report), encoding="utf-8")
