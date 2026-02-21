from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_step_router_correlation


def test_step_router_correlation_shapes_and_empty() -> None:
    empty = summarize_step_router_correlation([])
    assert "cause_step_metrics" in empty
    assert "cross_correlations" in empty
    assert isinstance(empty["cause_step_metrics"], list)
    assert isinstance(empty["cross_correlations"], dict)

    rows = [
        {
            "mode": "research_opt",
            "success": True,
            "output_schema_ok": True,
            "safe_fallback_used": False,
            "failure_type": "none",
            "router_dominant_cause": "sigma_drop",
            "sigma_after": 0.9,
            "law_score": 0.6,
            "cost": 1.2,
            "drift_after": 0.05,
        },
        {
            "mode": "robust_opt",
            "success": False,
            "output_schema_ok": False,
            "safe_fallback_used": True,
            "failure_type": "constraint_violation",
            "router_dominant_cause": "law_reject",
            "sigma_after": 0.4,
            "law_score": 0.2,
            "cost": 2.0,
            "drift_after": 0.2,
        },
    ]
    summary = summarize_step_router_correlation(rows)
    assert summary["cause_step_metrics"]
    assert summary["mode_step_quality"]
    assert summary["failure_type_mode_success"]
    assert summary["patch_effect_by_cause"]
    assert "step_success_vs_sigma_after" in summary["cross_correlations"]

