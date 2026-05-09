from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_strategy_meta_history_rows_v01(log_path: Path) -> list[dict[str, Any]]:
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


def build_strategy_meta_trend_report_v01(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "version": "strategy_meta_trend_report_v01",
        "rows_used": len(rows),
        "meta_assessment_frequency": build_meta_assessment_frequency_v01(rows),
        "converging_frequency_trend": build_assessment_presence_trend_v01(rows, "converging"),
        "diverging_frequency_trend": build_assessment_presence_trend_v01(rows, "diverging"),
        "dominant_strategy_persistence": build_dominant_strategy_persistence_v01(rows),
        "stability_score_trend": build_stability_score_trend_v01(rows),
        "long_term_drift_movement": build_long_term_drift_movement_v01(rows),
    }


def build_strategy_meta_trend_report_from_log_v01(log_path: Path) -> dict[str, Any]:
    return build_strategy_meta_trend_report_v01(load_strategy_meta_history_rows_v01(log_path))


def build_meta_assessment_frequency_v01(rows: list[dict[str, Any]]) -> dict[str, int]:
    frequency: dict[str, int] = {}
    for row in rows:
        assessment = str(row.get("meta_assessment") or "unknown")
        frequency[assessment] = frequency.get(assessment, 0) + 1
    return frequency


def build_assessment_presence_trend_v01(
    rows: list[dict[str, Any]],
    assessment: str,
) -> list[dict[str, Any]]:
    return [
        {
            "timestamp": row.get("timestamp"),
            "version_tag": row.get("version_tag"),
            "present": row.get("meta_assessment") == assessment,
        }
        for row in rows
    ]


def build_dominant_strategy_persistence_v01(rows: list[dict[str, Any]]) -> dict[str, Any]:
    strategy_ids = [row.get("dominant_strategy_id") for row in rows]
    strategy_ids = [strategy_id for strategy_id in strategy_ids if strategy_id]
    if not strategy_ids:
        return {
            "dominant_strategy_id": None,
            "persistence_count": 0,
            "persistence_ratio": 0.0,
        }

    counts: dict[str, int] = {}
    for strategy_id in strategy_ids:
        key = str(strategy_id)
        counts[key] = counts.get(key, 0) + 1

    dominant_strategy_id = max(sorted(counts), key=lambda key: counts[key])
    count = counts[dominant_strategy_id]
    return {
        "dominant_strategy_id": dominant_strategy_id,
        "persistence_count": count,
        "persistence_ratio": round(count / len(strategy_ids), 4),
    }


def build_stability_score_trend_v01(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    trend: list[dict[str, Any]] = []
    for row in rows:
        scores = row.get("stability_scores") if isinstance(row.get("stability_scores"), list) else []
        trend.append(
            {
                "timestamp": row.get("timestamp"),
                "version_tag": row.get("version_tag"),
                "last_stability_score": int(scores[-1]) if scores else 0,
                "score_count": len(scores),
            }
        )
    return trend


def build_long_term_drift_movement_v01(rows: list[dict[str, Any]]) -> dict[str, Any]:
    drift_points: list[float] = []
    for row in rows:
        points = (
            row.get("average_drift_points")
            if isinstance(row.get("average_drift_points"), list)
            else []
        )
        if points:
            drift_points.append(float(points[-1] or 0.0))

    if len(drift_points) < 2:
        return {
            "movement": "insufficient_data",
            "first_drift": drift_points[0] if drift_points else None,
            "last_drift": drift_points[-1] if drift_points else None,
        }
    if drift_points[-1] < drift_points[0]:
        movement = "decreasing"
    elif drift_points[-1] > drift_points[0]:
        movement = "increasing"
    else:
        movement = "flat"
    return {
        "movement": movement,
        "first_drift": drift_points[0],
        "last_drift": drift_points[-1],
    }


def render_strategy_meta_trend_report_markdown_v01(report: dict[str, Any]) -> str:
    lines = [
        "# strategy_meta_trend_report_v01",
        "",
        f"- rows_used: {report.get('rows_used')}",
        "",
        "## Meta Assessment Frequency",
        "",
    ]
    frequency = (
        report.get("meta_assessment_frequency")
        if isinstance(report.get("meta_assessment_frequency"), dict)
        else {}
    )
    if not frequency:
        lines.append("- none")
    else:
        for assessment, count in sorted(frequency.items()):
            lines.append(f"- {assessment}: {count}")

    persistence = (
        report.get("dominant_strategy_persistence")
        if isinstance(report.get("dominant_strategy_persistence"), dict)
        else {}
    )
    lines.extend(
        [
            "",
            "## Dominant Strategy Persistence",
            "",
            f"- dominant_strategy_id: {persistence.get('dominant_strategy_id')}",
            f"- persistence_ratio: {persistence.get('persistence_ratio')}",
            "",
            "## Long Term Drift Movement",
            "",
        ]
    )
    movement = (
        report.get("long_term_drift_movement")
        if isinstance(report.get("long_term_drift_movement"), dict)
        else {}
    )
    lines.append(f"- movement: {movement.get('movement')}")
    lines.append("")
    return "\n".join(lines)


def write_strategy_meta_trend_report_outputs_v01(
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
        out_md.write_text(render_strategy_meta_trend_report_markdown_v01(report), encoding="utf-8")
