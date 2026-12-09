from __future__ import annotations

from typing import Any


STABLE_DRIFT_VARIANCE_CEILING_V01 = 0.02


def evaluate_strategy_meta_v01(meta_report: dict[str, Any]) -> dict[str, Any]:
    stability_trend = (
        meta_report.get("stability_trend")
        if isinstance(meta_report.get("stability_trend"), list)
        else []
    )
    drift_trend = (
        meta_report.get("average_drift_trend")
        if isinstance(meta_report.get("average_drift_trend"), list)
        else []
    )
    best_frequency = (
        meta_report.get("best_strategy_frequency")
        if isinstance(meta_report.get("best_strategy_frequency"), dict)
        else {}
    )

    meta_assessment, meta_reason = classify_strategy_meta_v01(
        stability_trend=stability_trend,
        average_drift_trend=drift_trend,
        best_strategy_frequency=best_frequency,
    )

    return {
        "version": "strategy_meta_evaluator_v01",
        "meta_assessment": meta_assessment,
        "meta_reason": meta_reason,
        "rows_used": int(meta_report.get("rows_used") or 0),
        "dominant_strategy_id": find_dominant_strategy_v01(best_frequency),
        "best_strategy_frequency": best_frequency,
        "stability_scores": extract_stability_scores_v01(stability_trend),
        "average_drift_points": extract_average_drift_points_v01(drift_trend),
    }


def classify_strategy_meta_v01(
    *,
    stability_trend: list[Any],
    average_drift_trend: list[Any],
    best_strategy_frequency: dict[str, Any],
) -> tuple[str, str]:
    stability_scores = extract_stability_scores_v01(stability_trend)
    drift_points = extract_average_drift_points_v01(average_drift_trend)
    if len(stability_scores) < 2 or len(drift_points) < 2:
        return "insufficient_data", "fewer than two meta points; trend cannot be evaluated"

    dominant_strategy = find_dominant_strategy_v01(best_strategy_frequency)
    dominant_count = int(best_strategy_frequency.get(dominant_strategy) or 0)
    total_count = sum(int(value or 0) for value in best_strategy_frequency.values())
    dominance_ratio = dominant_count / total_count if total_count else 0.0

    drift_variance = max(drift_points) - min(drift_points)
    stability_non_decreasing = stability_scores[-1] >= stability_scores[0]
    drift_non_increasing = drift_points[-1] <= drift_points[0]

    if dominance_ratio >= 0.6 and stability_non_decreasing and drift_non_increasing:
        return "converging", "dominant strategy is frequent while stability improves or holds"

    if drift_variance <= STABLE_DRIFT_VARIANCE_CEILING_V01 and len(set(stability_scores)) <= 1:
        return "stable", "drift variance is low and stability scores are steady"

    if stability_scores[-1] < stability_scores[0] or drift_points[-1] > drift_points[0]:
        return "diverging", "stability decreased or average drift increased"

    return "stable", "meta trend is mixed but not worsening"


def find_dominant_strategy_v01(best_strategy_frequency: dict[str, Any]) -> str | None:
    if not best_strategy_frequency:
        return None
    return max(
        sorted(best_strategy_frequency),
        key=lambda key: int(best_strategy_frequency.get(key) or 0),
    )


def extract_stability_scores_v01(stability_trend: list[Any]) -> list[int]:
    return [
        int(item.get("stability_score") or 0)
        for item in stability_trend
        if isinstance(item, dict)
    ]


def extract_average_drift_points_v01(average_drift_trend: list[Any]) -> list[float]:
    return [
        float(item.get("average_drift") or 0.0)
        for item in average_drift_trend
        if isinstance(item, dict)
    ]
