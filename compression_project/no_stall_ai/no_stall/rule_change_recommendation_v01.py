from __future__ import annotations

from typing import Any


def recommend_rule_change_v01(
    evaluator_result: dict[str, Any],
    replay_report: dict[str, Any],
) -> dict[str, Any]:
    drift_assessment = str(evaluator_result.get("drift_assessment") or "insufficient_data")
    recommendation, recommendation_reason = _recommendation_from_assessment_v01(
        drift_assessment=drift_assessment,
        safe_rule_change=bool(evaluator_result.get("safe_rule_change")),
    )

    return {
        "version": "rule_change_recommendation_v01",
        "recommendation": recommendation,
        "recommendation_reason": recommendation_reason,
        "drift_assessment": drift_assessment,
        "safe_rule_change": bool(evaluator_result.get("safe_rule_change")),
        "decision_drift_rate": float(evaluator_result.get("decision_drift_rate") or 0.0),
        "rows_used": int(replay_report.get("rows_used") or evaluator_result.get("rows_used") or 0),
        "changed_count": int(
            replay_report.get("changed_count") or evaluator_result.get("changed_count") or 0
        ),
        "decision_delta": replay_report.get("decision_delta")
        or evaluator_result.get("decision_delta")
        or {},
    }


def _recommendation_from_assessment_v01(
    *,
    drift_assessment: str,
    safe_rule_change: bool,
) -> tuple[str, str]:
    if drift_assessment == "safe" and safe_rule_change:
        return (
            "candidate_for_adoption",
            "drift assessment is safe; candidate may be reviewed for adoption",
        )
    if drift_assessment == "review":
        return (
            "review_more",
            "drift assessment requires more review before adoption",
        )
    if drift_assessment == "risky":
        return (
            "reject_change",
            "drift assessment is risky; reject the rule change candidate",
        )
    return (
        "keep",
        "insufficient data or unknown assessment; keep current rules",
    )
