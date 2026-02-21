from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_multi_condition_fusion


def test_fusion_transition_influence_in_summary() -> None:
    rows = [
        {
            "mode": "research_opt",
            "fusion_mode_used": "research_opt",
            "router_dominant_cause": "sigma_drop",
            "fusion_cause_used": "sigma_drop",
            "fusion_terms_used": "t1",
            "fusion_prior_used": 0.1,
            "fusion_transition_prior_used": 0.02,
            "success": True,
            "timestamp": "2026-02-10T10:00:00+00:00",
        },
        {
            "mode": "research_opt",
            "fusion_mode_used": "research_opt",
            "router_dominant_cause": "sigma_drop",
            "fusion_cause_used": "sigma_drop",
            "fusion_terms_used": "t1",
            "fusion_prior_used": 0.2,
            "fusion_transition_prior_used": 0.04,
            "success": False,
            "timestamp": "2026-02-11T10:00:00+00:00",
        },
    ]
    out = summarize_multi_condition_fusion(rows)
    assert "fusion_transition_influence" in out
    assert out["fusion_transition_influence"] is not None

