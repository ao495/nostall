from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_fusion_stable_patterns


def test_fusion_pattern_analysis_keys() -> None:
    rows = []
    for i in range(12):
        rows.append(
            {
                "mode": "research_opt" if i < 8 else "creative_opt",
                "fusion_mode_used": "research_opt" if i < 8 else "creative_opt",
                "router_dominant_cause": "sigma_drop" if i < 8 else "law_reject",
                "fusion_cause_used": "sigma_drop" if i < 8 else "law_reject",
                "fusion_terms_used": "t1" if i < 8 else "t2",
                "fusion_prior_used": 0.1 + (0.01 * i),
                "fusion_transition_prior_used": 0.02,
                "fusion_stability_index": 0.78,
                "success": True if i % 2 == 0 else False,
                "timestamp": f"2026-02-{10 + (i // 4):02d}T12:00:00+00:00",
            }
        )
    out = summarize_fusion_stable_patterns(rows)
    assert "top_pattern" in out
    assert "pattern_stability_curve" in out
    assert "pattern_support_by_cluster" in out
    assert "stable_patterns" in out

