from __future__ import annotations

from typing import Any


STABILIZING_DRIFT_CEILING_V01 = 0.05


def evaluate_rule_change_trend_v01(history_report: dict[str, Any]) -> dict[str, Any]:
    trend = history_report.get("drift_trend") if isinstance(history_report.get("drift_trend"), list) else []
    assessments = (
        history_report.get("drift_assessment_frequency")
        if isinstance(history_report.get("drift_assessment_frequency"), dict)
        else {}
    )

    trend_assessment, trend_reason = classify_rule_change_trend_v01(
        drift_trend=trend,
        drift_assessment_frequency=assessments,
    )

    return {
        "version": "rule_change_trend_evaluator_v01",
        "trend_assessment": trend_assessment,
        "trend_reason": trend_reason,
        "rows_used": int(history_report.get("rows_used") or 0),
        "drift_points": [
            float(point.get("decision_drift_rate") or 0.0)
            for point in trend
            if isinstance(point, dict)
        ],
        "drift_assessment_frequency": assessments,
    }


def classify_rule_change_trend_v01(
    *,
    drift_trend: list[Any],
    drift_assessment_frequency: dict[str, Any],
) -> tuple[str, str]:
    drift_points = [
        float(point.get("decision_drift_rate") or 0.0)
        for point in drift_trend
        if isinstance(point, dict)
    ]
    if len(drift_points) < 2:
        return "insufficient_data", "fewer than two drift points; trend cannot be evaluated"

    if int(drift_assessment_frequency.get("risky") or 0) > 0 and drift_points[-1] > drift_points[0]:
        return "unstable", "risky assessments exist and drift increased over the trend"

    if drift_points[-1] < drift_points[0]:
        return "improving", "decision drift decreased over the trend"

    max_drift = max(drift_points)
    min_drift = min(drift_points)
    if max_drift <= STABILIZING_DRIFT_CEILING_V01 and (max_drift - min_drift) <= 0.01:
        return "stabilizing", "decision drift stayed low and stable"

    return "unstable", "decision drift did not improve or stay within the stable ceiling"
