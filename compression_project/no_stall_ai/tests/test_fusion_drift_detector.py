from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_fusion_drift


def test_fusion_drift_detector_outputs_expected_keys() -> None:
    rows = [
        {
            "mode": "research_opt",
            "fusion_mode_used": "research_opt",
            "fusion_cause_used": "sigma_drop",
            "fusion_prior_used": 0.2,
            "success": True,
            "timestamp": "2026-02-14T10:00:00+00:00",
        },
        {
            "mode": "research_opt",
            "fusion_mode_used": "research_opt",
            "fusion_cause_used": "sigma_drop",
            "fusion_prior_used": 0.1,
            "success": True,
            "timestamp": "2026-02-14T11:00:00+00:00",
        },
        {
            "mode": "robust_opt",
            "fusion_mode_used": "robust_opt",
            "fusion_cause_used": "law_reject",
            "fusion_prior_used": -0.1,
            "success": False,
            "timestamp": "2026-02-14T12:00:00+00:00",
        },
    ]
    out = summarize_fusion_drift(rows)
    assert "fusion_mode_entropy" in out
    assert "fusion_cause_shift" in out
    assert "fusion_success_corr_delta" in out
    assert "needs_rebalance" in out
