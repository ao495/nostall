from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_fusion_stable_patterns


def test_global_stability_fields_in_analysis_summary() -> None:
    rows = []
    for i in range(10):
        rows.append(
            {
                "mode": "research_opt",
                "fusion_mode_used": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "fusion_cause_used": "sigma_drop",
                "fusion_terms_used": "t1",
                "fusion_prior_used": 0.1 + (i * 0.01),
                "fusion_transition_prior_used": 0.02,
                "fusion_stability_index": 0.75,
                "fusion_stable_pattern_top_id": "p1",
                "fusion_stable_pattern_prior_used": 0.03,
                "fusion_stable_pattern_temporal_weight": 0.65,
                "fusion_stable_pattern_final_prior": 0.025,
                "fusion_stable_pattern_drift": -0.01,
                "fusion_stable_pattern_forecast": 0.7,
                "fusion_stable_pattern_forecast_prior_raw": 0.7,
                "fusion_forecast_stability_index": 0.8,
                "fusion_stable_pattern_forecast_prior_used": 0.63,
                "fusion_global_stability": 0.74 + (i * 0.005),
                "fusion_global_stability_class": "Moderate" if i < 5 else "Stable",
                "success": True if i % 2 == 0 else False,
                "timestamp": f"2026-02-{10 + (i // 3):02d}T12:00:00+00:00",
            }
        )
    out = summarize_fusion_stable_patterns(rows)
    assert "global_stability_avg" in out
    assert "global_stability_latest" in out
    assert "global_stability_class_distribution" in out
