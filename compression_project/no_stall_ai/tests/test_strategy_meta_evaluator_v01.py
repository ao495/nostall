from __future__ import annotations

from no_stall.strategy_meta_evaluator_v01 import evaluate_strategy_meta_v01


def _meta_report(
    *,
    frequency: dict[str, int],
    scores: list[int],
    drift: list[float],
) -> dict:
    return {
        "version": "strategy_meta_report_v01",
        "rows_used": len(scores),
        "best_strategy_frequency": frequency,
        "stability_trend": [
            {
                "version_tag": f"resident-layer-v2.{index}",
                "best_strategy_id": "candidate",
                "stability_score": score,
            }
            for index, score in enumerate(scores)
        ],
        "average_drift_trend": [
            {
                "version_tag": f"resident-layer-v2.{index}",
                "best_strategy_id": "candidate",
                "average_drift": drift_point,
            }
            for index, drift_point in enumerate(drift)
        ],
    }


def test_evaluate_strategy_meta_v01_marks_dominant_improving_strategy_converging() -> None:
    result = evaluate_strategy_meta_v01(
        _meta_report(
            frequency={"improving": 3, "stabilizing": 1},
            scores=[2, 3, 3, 3],
            drift=[0.08, 0.06, 0.05, 0.04],
        )
    )
    assert result["version"] == "strategy_meta_evaluator_v01"
    assert result["meta_assessment"] == "converging"
    assert result["dominant_strategy_id"] == "improving"
    assert "dominant strategy" in result["meta_reason"]


def test_evaluate_strategy_meta_v01_marks_rising_drift_diverging() -> None:
    result = evaluate_strategy_meta_v01(
        _meta_report(
            frequency={"unstable": 2, "improving": 1},
            scores=[3, 2, 1],
            drift=[0.04, 0.08, 0.12],
        )
    )
    assert result["meta_assessment"] == "diverging"
    assert "average drift increased" in result["meta_reason"]


def test_evaluate_strategy_meta_v01_marks_low_variance_stable() -> None:
    result = evaluate_strategy_meta_v01(
        _meta_report(
            frequency={"stabilizing": 1, "improving": 1},
            scores=[2, 2, 2],
            drift=[0.03, 0.035, 0.04],
        )
    )
    assert result["meta_assessment"] == "stable"
    assert "variance is low" in result["meta_reason"]


def test_evaluate_strategy_meta_v01_marks_single_point_insufficient_data() -> None:
    result = evaluate_strategy_meta_v01(
        _meta_report(frequency={"improving": 1}, scores=[3], drift=[0.02])
    )
    assert result["meta_assessment"] == "insufficient_data"
    assert "fewer than two" in result["meta_reason"]


def test_strategy_meta_evaluator_v01_does_not_emit_deployment_or_execution_fields() -> None:
    result = evaluate_strategy_meta_v01(
        _meta_report(
            frequency={"improving": 3},
            scores=[2, 3, 3],
            drift=[0.08, 0.05, 0.04],
        )
    )
    assert "strategy_deployment" not in result
    assert "adoption_result" not in result
    assert "rule_update" not in result
    assert "execution_result" not in result
    assert "mutation" not in result
