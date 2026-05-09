from __future__ import annotations

from no_stall.rule_change_evaluator_v01 import evaluate_rule_change_v01


def _report(*, rows_used: int, changed_count: int, drift_rate: float) -> dict:
    return {
        "version": "gate_replay_report_v01",
        "rows_used": rows_used,
        "changed_count": changed_count,
        "decision_drift_rate": drift_rate,
        "decision_delta": {"allow->hold": changed_count},
    }


def test_evaluate_rule_change_v01_marks_low_drift_safe() -> None:
    result = evaluate_rule_change_v01(
        _report(rows_used=100, changed_count=4, drift_rate=0.04)
    )
    assert result["version"] == "rule_change_evaluator_v01"
    assert result["safe_rule_change"] is True
    assert result["drift_assessment"] == "safe"
    assert "below safe threshold" in result["evaluation_reason"]


def test_evaluate_rule_change_v01_marks_high_drift_risky() -> None:
    result = evaluate_rule_change_v01(
        _report(rows_used=100, changed_count=31, drift_rate=0.31)
    )
    assert result["safe_rule_change"] is False
    assert result["drift_assessment"] == "risky"
    assert "above risky threshold" in result["evaluation_reason"]


def test_evaluate_rule_change_v01_marks_middle_drift_review() -> None:
    result = evaluate_rule_change_v01(
        _report(rows_used=100, changed_count=20, drift_rate=0.20)
    )
    assert result["safe_rule_change"] is False
    assert result["drift_assessment"] == "review"


def test_evaluate_rule_change_v01_keeps_boundary_values_for_review() -> None:
    safe_boundary = evaluate_rule_change_v01(
        _report(rows_used=100, changed_count=5, drift_rate=0.05)
    )
    risky_boundary = evaluate_rule_change_v01(
        _report(rows_used=100, changed_count=30, drift_rate=0.30)
    )
    assert safe_boundary["drift_assessment"] == "review"
    assert risky_boundary["drift_assessment"] == "review"


def test_evaluate_rule_change_v01_blocks_without_rows() -> None:
    result = evaluate_rule_change_v01(
        _report(rows_used=0, changed_count=0, drift_rate=0.0)
    )
    assert result["safe_rule_change"] is False
    assert result["drift_assessment"] == "insufficient_data"


def test_evaluate_rule_change_v01_does_not_emit_mutation_or_execution_fields() -> None:
    result = evaluate_rule_change_v01(
        _report(rows_used=100, changed_count=1, drift_rate=0.01)
    )
    assert "rule_update" not in result
    assert "execution_result" not in result
    assert "mutation" not in result
