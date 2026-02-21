from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_fusion_transitions


def test_fusion_transition_analysis_summary_keys() -> None:
    rows = []
    # Day 1: combo A
    for i in range(5):
        rows.append(
            {
                "mode": "research_opt",
                "fusion_mode_used": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "fusion_cause_used": "sigma_drop",
                "fusion_terms_used": "t1",
                "fusion_prior_used": 0.1,
                "success": False if i < 4 else True,
                "timestamp": f"2026-02-10T11:0{i}:00+00:00",
            }
        )
    # Day 2: combo B
    for i in range(6):
        rows.append(
            {
                "mode": "creative_opt",
                "fusion_mode_used": "creative_opt",
                "router_dominant_cause": "law_reject",
                "fusion_cause_used": "law_reject",
                "fusion_terms_used": "t2",
                "fusion_prior_used": 0.2,
                "success": True,
                "timestamp": f"2026-02-11T11:0{i}:00+00:00",
            }
        )

    out = summarize_fusion_transitions(rows)
    assert "total_transitions" in out
    assert "major_transitions" in out
    assert "cluster_involved" in out
    assert "fusion_transitions" in out
    assert out["total_transitions"] >= 1

