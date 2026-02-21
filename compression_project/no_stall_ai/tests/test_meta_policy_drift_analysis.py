from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_meta_policy_drift


def test_meta_policy_drift_summary_fields() -> None:
    rows = [
        {
            "meta_policy_drift": {"avg_drift": 0.04, "drift_accel": 0.01, "variance": 0.002},
            "meta_policy_regime": "Adaptive",
            "meta_policy_stability_score": 0.72,
            "success": True,
        },
        {
            "meta_policy_drift": {"avg_drift": 0.09, "drift_accel": 0.04, "variance": 0.01},
            "meta_policy_regime": "Unstable",
            "meta_policy_stability_score": 0.41,
            "success": False,
        },
    ]
    out = summarize_meta_policy_drift(rows)
    assert out["avg_drift"] is not None
    assert out["avg_drift_accel"] is not None
    assert out["drift_volatility"] is not None
    assert out["stability_score_mean"] is not None
    assert out["regime_histogram"].get("Adaptive", 0) == 1
    assert out["regime_histogram"].get("Unstable", 0) == 1

