from __future__ import annotations

from no_stall.rule_change_recommendation_v01 import recommend_rule_change_v01


def _evaluator_result(
    *,
    assessment: str,
    safe: bool,
    drift_rate: float = 0.0,
) -> dict:
    return {
        "version": "rule_change_evaluator_v01",
        "safe_rule_change": safe,
        "drift_assessment": assessment,
        "decision_drift_rate": drift_rate,
        "rows_used": 100,
        "changed_count": int(drift_rate * 100),
        "decision_delta": {"allow->hold": int(drift_rate * 100)},
    }


def _replay_report(*, rows_used: int = 100, changed_count: int = 0) -> dict:
    return {
        "version": "gate_replay_report_v01",
        "rows_used": rows_used,
        "changed_count": changed_count,
        "decision_drift_rate": changed_count / rows_used if rows_used else 0.0,
        "decision_delta": {"allow->hold": changed_count},
    }


def test_recommend_rule_change_v01_marks_safe_as_candidate_for_adoption() -> None:
    result = recommend_rule_change_v01(
        _evaluator_result(assessment="safe", safe=True, drift_rate=0.04),
        _replay_report(changed_count=4),
    )
    assert result["version"] == "rule_change_recommendation_v01"
    assert result["recommendation"] == "candidate_for_adoption"
    assert "reviewed for adoption" in result["recommendation_reason"]


def test_recommend_rule_change_v01_marks_review_as_review_more() -> None:
    result = recommend_rule_change_v01(
        _evaluator_result(assessment="review", safe=False, drift_rate=0.20),
        _replay_report(changed_count=20),
    )
    assert result["recommendation"] == "review_more"


def test_recommend_rule_change_v01_marks_risky_as_reject_change() -> None:
    result = recommend_rule_change_v01(
        _evaluator_result(assessment="risky", safe=False, drift_rate=0.31),
        _replay_report(changed_count=31),
    )
    assert result["recommendation"] == "reject_change"


def test_recommend_rule_change_v01_marks_insufficient_data_as_keep() -> None:
    result = recommend_rule_change_v01(
        _evaluator_result(assessment="insufficient_data", safe=False),
        _replay_report(rows_used=0),
    )
    assert result["recommendation"] == "keep"
    assert "keep current rules" in result["recommendation_reason"]


def test_recommend_rule_change_v01_unknown_assessment_keeps_current_rules() -> None:
    result = recommend_rule_change_v01(
        _evaluator_result(assessment="unknown", safe=False),
        _replay_report(),
    )
    assert result["recommendation"] == "keep"


def test_recommend_rule_change_v01_does_not_emit_mutation_or_execution_fields() -> None:
    result = recommend_rule_change_v01(
        _evaluator_result(assessment="safe", safe=True, drift_rate=0.01),
        _replay_report(changed_count=1),
    )
    assert "rule_update" not in result
    assert "execution_result" not in result
    assert "mutation" not in result
