from __future__ import annotations

from typing import Any


SAFE_DRIFT_THRESHOLD_V01 = 0.05
RISKY_DRIFT_THRESHOLD_V01 = 0.30


def evaluate_rule_change_v01(replay_report: dict[str, Any]) -> dict[str, Any]:
    rows_used = int(replay_report.get("rows_used") or 0)
    changed_count = int(replay_report.get("changed_count") or 0)
    drift_rate = float(replay_report.get("decision_drift_rate") or 0.0)

    if rows_used <= 0:
        safe_rule_change = False
        drift_assessment = "insufficient_data"
        evaluation_reason = "rows_used=0; rule change safety cannot be evaluated"
    elif drift_rate < SAFE_DRIFT_THRESHOLD_V01:
        safe_rule_change = True
        drift_assessment = "safe"
        evaluation_reason = (
            f"decision_drift_rate={drift_rate} below safe threshold "
            f"{SAFE_DRIFT_THRESHOLD_V01}"
        )
    elif drift_rate > RISKY_DRIFT_THRESHOLD_V01:
        safe_rule_change = False
        drift_assessment = "risky"
        evaluation_reason = (
            f"decision_drift_rate={drift_rate} above risky threshold "
            f"{RISKY_DRIFT_THRESHOLD_V01}"
        )
    else:
        safe_rule_change = False
        drift_assessment = "review"
        evaluation_reason = (
            f"decision_drift_rate={drift_rate} requires review between "
            f"{SAFE_DRIFT_THRESHOLD_V01} and {RISKY_DRIFT_THRESHOLD_V01}"
        )

    return {
        "version": "rule_change_evaluator_v01",
        "safe_rule_change": safe_rule_change,
        "drift_assessment": drift_assessment,
        "decision_drift_rate": drift_rate,
        "rows_used": rows_used,
        "changed_count": changed_count,
        "decision_delta": replay_report.get("decision_delta") or {},
        "thresholds": {
            "safe_below": SAFE_DRIFT_THRESHOLD_V01,
            "risky_above": RISKY_DRIFT_THRESHOLD_V01,
        },
        "evaluation_reason": evaluation_reason,
    }
