from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_fusion_clusters


def test_fusion_cluster_analysis_summary_keys() -> None:
    rows = []
    for i in range(8):
        rows.append(
            {
                "mode": "research_opt",
                "fusion_mode_used": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "fusion_cause_used": "sigma_drop",
                "fusion_terms_used": "success=0.5|failure=-0.4|drift=0.2|violation=-0.3",
                "fusion_prior_used": 0.1 + (i * 0.01),
                "success": True if i % 2 == 0 else False,
                "timestamp": f"2026-02-14T1{i}:00:00+00:00",
            }
        )
    out = summarize_fusion_clusters(rows)
    assert "total_clusters" in out
    assert "density_rank" in out
    assert "cluster_mode_distribution" in out
    assert "cluster_cause_distribution" in out
