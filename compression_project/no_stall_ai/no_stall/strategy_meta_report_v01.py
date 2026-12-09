from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_strategy_history_rows_v01(log_path: Path) -> list[dict[str, Any]]:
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


def build_strategy_meta_report_v01(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "version": "strategy_meta_report_v01",
        "rows_used": len(rows),
        "best_strategy_frequency": build_best_strategy_frequency_v01(rows),
        "stability_trend": build_stability_trend_v01(rows),
        "average_drift_trend": build_average_drift_trend_v01(rows),
        "recommendation_trend": build_recommendation_trend_v01(rows),
    }


def build_strategy_meta_report_from_log_v01(log_path: Path) -> dict[str, Any]:
    return build_strategy_meta_report_v01(load_strategy_history_rows_v01(log_path))


def build_best_strategy_frequency_v01(rows: list[dict[str, Any]]) -> dict[str, int]:
    frequency: dict[str, int] = {}
    for row in rows:
        strategy_id = str(row.get("best_strategy_id") or "unknown")
        frequency[strategy_id] = frequency.get(strategy_id, 0) + 1
    return frequency


def build_stability_trend_v01(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    trend: list[dict[str, Any]] = []
    for row in rows:
        best = _first_ranked_strategy_v01(row)
        trend.append(
            {
                "timestamp": row.get("timestamp"),
                "version_tag": row.get("version_tag"),
                "best_strategy_id": row.get("best_strategy_id"),
                "best_trend_assessment": row.get("best_trend_assessment"),
                "stability_score": int(best.get("stability_score") or 0),
            }
        )
    return trend


def build_average_drift_trend_v01(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    trend: list[dict[str, Any]] = []
    for row in rows:
        best = _first_ranked_strategy_v01(row)
        trend.append(
            {
                "timestamp": row.get("timestamp"),
                "version_tag": row.get("version_tag"),
                "best_strategy_id": row.get("best_strategy_id"),
                "average_drift": float(best.get("average_drift") or 0.0),
            }
        )
    return trend


def build_recommendation_trend_v01(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    trend: list[dict[str, Any]] = []
    for row in rows:
        best = _first_ranked_strategy_v01(row)
        trend.append(
            {
                "timestamp": row.get("timestamp"),
                "version_tag": row.get("version_tag"),
                "best_strategy_id": row.get("best_strategy_id"),
                "candidate_for_adoption_count": int(
                    best.get("candidate_for_adoption_count") or 0
                ),
                "reject_change_count": int(best.get("reject_change_count") or 0),
            }
        )
    return trend


def render_strategy_meta_report_markdown_v01(report: dict[str, Any]) -> str:
    lines = [
        "# strategy_meta_report_v01",
        "",
        f"- rows_used: {report.get('rows_used')}",
        "",
        "## Best Strategy Frequency",
        "",
    ]
    frequency = (
        report.get("best_strategy_frequency")
        if isinstance(report.get("best_strategy_frequency"), dict)
        else {}
    )
    if not frequency:
        lines.append("- none")
    else:
        for strategy_id, count in sorted(frequency.items()):
            lines.append(f"- {strategy_id}: {count}")

    lines.extend(["", "## Stability Trend", ""])
    stability_trend = (
        report.get("stability_trend") if isinstance(report.get("stability_trend"), list) else []
    )
    if not stability_trend:
        lines.append("- none")
    else:
        for item in stability_trend:
            lines.append(
                "- "
                f"{item.get('version_tag')} "
                f"{item.get('best_strategy_id')} "
                f"score={item.get('stability_score')}"
            )

    lines.extend(["", "## Average Drift Trend", ""])
    drift_trend = (
        report.get("average_drift_trend")
        if isinstance(report.get("average_drift_trend"), list)
        else []
    )
    if not drift_trend:
        lines.append("- none")
    else:
        for item in drift_trend:
            lines.append(
                "- "
                f"{item.get('version_tag')} "
                f"{item.get('best_strategy_id')} "
                f"avg_drift={item.get('average_drift')}"
            )

    lines.append("")
    return "\n".join(lines)


def write_strategy_meta_report_outputs_v01(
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
        out_md.write_text(render_strategy_meta_report_markdown_v01(report), encoding="utf-8")


def _first_ranked_strategy_v01(row: dict[str, Any]) -> dict[str, Any]:
    ranked = row.get("ranked_strategies_summary")
    if not isinstance(ranked, list) or not ranked:
        return {}
    first = ranked[0]
    return first if isinstance(first, dict) else {}
