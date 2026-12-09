from __future__ import annotations

from typing import Any


ASSESSMENT_SCORE_V01 = {
    "improving": 3,
    "stabilizing": 2,
    "insufficient_data": 1,
    "unstable": 0,
}


def compare_rule_strategies_v01(strategies: list[dict[str, Any]]) -> dict[str, Any]:
    compared = [build_strategy_summary_v01(strategy) for strategy in strategies]
    ranked = sorted(
        compared,
        key=lambda item: (
            item["stability_score"],
            -item["average_drift"],
            item["candidate_for_adoption_count"],
        ),
        reverse=True,
    )

    return {
        "version": "rule_strategy_comparison_v01",
        "strategy_count": len(compared),
        "strategies": compared,
        "ranked_strategies": ranked,
        "comparison_summary": build_comparison_summary_v01(ranked),
    }


def build_strategy_summary_v01(strategy: dict[str, Any]) -> dict[str, Any]:
    strategy_id = str(strategy.get("strategy_id") or "unknown")
    history_report = (
        strategy.get("history_report") if isinstance(strategy.get("history_report"), dict) else {}
    )
    trend_evaluation = (
        strategy.get("trend_evaluation")
        if isinstance(strategy.get("trend_evaluation"), dict)
        else {}
    )
    version_comparison = (
        history_report.get("version_comparison")
        if isinstance(history_report.get("version_comparison"), dict)
        else {}
    )
    recommendation_frequency = (
        history_report.get("recommendation_frequency")
        if isinstance(history_report.get("recommendation_frequency"), dict)
        else {}
    )

    average_drift = compute_average_strategy_drift_v01(version_comparison)
    trend_assessment = str(trend_evaluation.get("trend_assessment") or "insufficient_data")
    stability_score = ASSESSMENT_SCORE_V01.get(trend_assessment, 1)

    return {
        "strategy_id": strategy_id,
        "trend_assessment": trend_assessment,
        "trend_reason": trend_evaluation.get("trend_reason"),
        "stability_score": stability_score,
        "average_drift": average_drift,
        "candidate_for_adoption_count": int(
            recommendation_frequency.get("candidate_for_adoption") or 0
        ),
        "reject_change_count": int(recommendation_frequency.get("reject_change") or 0),
        "version_count": len(version_comparison),
        "recommendation_frequency": recommendation_frequency,
        "drift_assessment_frequency": history_report.get("drift_assessment_frequency") or {},
    }


def compute_average_strategy_drift_v01(version_comparison: dict[str, Any]) -> float:
    if not version_comparison:
        return 0.0

    drift_values = []
    for data in version_comparison.values():
        if not isinstance(data, dict):
            continue
        drift_values.append(float(data.get("average_decision_drift_rate") or 0.0))
    if not drift_values:
        return 0.0
    return round(sum(drift_values) / len(drift_values), 4)


def build_comparison_summary_v01(ranked_strategies: list[dict[str, Any]]) -> dict[str, Any]:
    if not ranked_strategies:
        return {
            "best_strategy_id": None,
            "best_trend_assessment": "insufficient_data",
            "comparison_reason": "no strategies provided",
        }

    best = ranked_strategies[0]
    return {
        "best_strategy_id": best["strategy_id"],
        "best_trend_assessment": best["trend_assessment"],
        "comparison_reason": (
            f"{best['strategy_id']} ranked highest by stability_score="
            f"{best['stability_score']} and average_drift={best['average_drift']}"
        ),
    }
