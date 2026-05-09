from __future__ import annotations

from no_stall.rule_change_trend_evaluator_v01 import evaluate_rule_change_trend_v01


def _history_report(*, rates: list[float], assessments: dict[str, int] | None = None) -> dict:
    return {
        "version": "rule_change_history_report_v01",
        "rows_used": len(rates),
        "drift_trend": [
            {
                "timestamp": f"2026-05-09T00:0{index}:00+00:00",
                "version_tag": f"resident-layer-v2.{index}",
                "decision_drift_rate": rate,
                "changed_count": int(rate * 100),
                "rows_used": 100,
            }
            for index, rate in enumerate(rates)
        ],
        "drift_assessment_frequency": assessments or {},
    }


def test_evaluate_rule_change_trend_v01_marks_decreasing_drift_improving() -> None:
    result = evaluate_rule_change_trend_v01(
        _history_report(rates=[0.25, 0.12, 0.04], assessments={"review": 2, "safe": 1})
    )
    assert result["version"] == "rule_change_trend_evaluator_v01"
    assert result["trend_assessment"] == "improving"
    assert "decreased" in result["trend_reason"]


def test_evaluate_rule_change_trend_v01_marks_risky_increasing_unstable() -> None:
    result = evaluate_rule_change_trend_v01(
        _history_report(rates=[0.1, 0.2, 0.4], assessments={"risky": 1})
    )
    assert result["trend_assessment"] == "unstable"
    assert "risky assessments" in result["trend_reason"]


def test_evaluate_rule_change_trend_v01_marks_low_flat_drift_stabilizing() -> None:
    result = evaluate_rule_change_trend_v01(
        _history_report(rates=[0.02, 0.025, 0.03], assessments={"safe": 3})
    )
    assert result["trend_assessment"] == "stabilizing"
    assert "low and stable" in result["trend_reason"]


def test_evaluate_rule_change_trend_v01_marks_single_point_insufficient_data() -> None:
    result = evaluate_rule_change_trend_v01(
        _history_report(rates=[0.02], assessments={"safe": 1})
    )
    assert result["trend_assessment"] == "insufficient_data"
    assert "fewer than two" in result["trend_reason"]


def test_evaluate_rule_change_trend_v01_marks_non_improving_high_drift_unstable() -> None:
    result = evaluate_rule_change_trend_v01(
        _history_report(rates=[0.2, 0.2, 0.21], assessments={"review": 3})
    )
    assert result["trend_assessment"] == "unstable"


def test_rule_change_trend_evaluator_v01_does_not_emit_adoption_or_execution_fields() -> None:
    result = evaluate_rule_change_trend_v01(
        _history_report(rates=[0.25, 0.12, 0.04], assessments={"safe": 1})
    )
    assert "rule_update" not in result
    assert "adoption_result" not in result
    assert "execution_result" not in result
    assert "mutation" not in result
