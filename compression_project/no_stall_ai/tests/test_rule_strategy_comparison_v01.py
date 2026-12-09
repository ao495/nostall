from __future__ import annotations

from no_stall.rule_strategy_comparison_v01 import compare_rule_strategies_v01


def _history_report(
    *,
    recommendation_frequency: dict[str, int],
    version_rates: dict[str, float],
    drift_assessments: dict[str, int] | None = None,
) -> dict:
    return {
        "version": "rule_change_history_report_v01",
        "rows_used": sum(recommendation_frequency.values()),
        "recommendation_frequency": recommendation_frequency,
        "drift_assessment_frequency": drift_assessments or {},
        "version_comparison": {
            version_tag: {
                "count": 1,
                "average_decision_drift_rate": drift_rate,
                "recommendation_frequency": recommendation_frequency,
                "drift_assessment_frequency": drift_assessments or {},
            }
            for version_tag, drift_rate in version_rates.items()
        },
    }


def _trend(assessment: str, reason: str = "trend reason") -> dict:
    return {
        "version": "rule_change_trend_evaluator_v01",
        "trend_assessment": assessment,
        "trend_reason": reason,
    }


def test_compare_rule_strategies_v01_ranks_improving_strategy_first() -> None:
    result = compare_rule_strategies_v01(
        [
            {
                "strategy_id": "stable-low",
                "history_report": _history_report(
                    recommendation_frequency={"candidate_for_adoption": 2},
                    version_rates={"v1": 0.02, "v2": 0.03},
                    drift_assessments={"safe": 2},
                ),
                "trend_evaluation": _trend("stabilizing"),
            },
            {
                "strategy_id": "improving",
                "history_report": _history_report(
                    recommendation_frequency={"candidate_for_adoption": 3},
                    version_rates={"v1": 0.1, "v2": 0.04},
                    drift_assessments={"safe": 1, "review": 1},
                ),
                "trend_evaluation": _trend("improving"),
            },
        ]
    )
    assert result["version"] == "rule_strategy_comparison_v01"
    assert result["comparison_summary"]["best_strategy_id"] == "improving"
    assert result["ranked_strategies"][0]["trend_assessment"] == "improving"


def test_compare_rule_strategies_v01_compares_average_drift_with_same_assessment() -> None:
    result = compare_rule_strategies_v01(
        [
            {
                "strategy_id": "higher-drift",
                "history_report": _history_report(
                    recommendation_frequency={"candidate_for_adoption": 2},
                    version_rates={"v1": 0.04, "v2": 0.05},
                ),
                "trend_evaluation": _trend("stabilizing"),
            },
            {
                "strategy_id": "lower-drift",
                "history_report": _history_report(
                    recommendation_frequency={"candidate_for_adoption": 1},
                    version_rates={"v1": 0.01, "v2": 0.02},
                ),
                "trend_evaluation": _trend("stabilizing"),
            },
        ]
    )
    assert result["comparison_summary"]["best_strategy_id"] == "lower-drift"
    assert result["ranked_strategies"][0]["average_drift"] == 0.015


def test_compare_rule_strategies_v01_handles_empty_input() -> None:
    result = compare_rule_strategies_v01([])
    assert result["strategy_count"] == 0
    assert result["comparison_summary"] == {
        "best_strategy_id": None,
        "best_trend_assessment": "insufficient_data",
        "comparison_reason": "no strategies provided",
    }


def test_compare_rule_strategies_v01_counts_recommendation_outcomes() -> None:
    result = compare_rule_strategies_v01(
        [
            {
                "strategy_id": "mixed",
                "history_report": _history_report(
                    recommendation_frequency={
                        "candidate_for_adoption": 2,
                        "reject_change": 1,
                    },
                    version_rates={"v1": 0.2},
                    drift_assessments={"risky": 1},
                ),
                "trend_evaluation": _trend("unstable"),
            }
        ]
    )
    summary = result["strategies"][0]
    assert summary["candidate_for_adoption_count"] == 2
    assert summary["reject_change_count"] == 1


def test_rule_strategy_comparison_v01_does_not_emit_adoption_or_execution_fields() -> None:
    result = compare_rule_strategies_v01(
        [
            {
                "strategy_id": "candidate",
                "history_report": _history_report(
                    recommendation_frequency={"candidate_for_adoption": 1},
                    version_rates={"v1": 0.01},
                ),
                "trend_evaluation": _trend("improving"),
            }
        ]
    )
    assert "rule_update" not in result
    assert "adoption_result" not in result
    assert "execution_result" not in result
    assert "mutation" not in result
