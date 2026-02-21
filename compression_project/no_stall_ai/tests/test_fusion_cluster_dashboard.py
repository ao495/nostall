from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_fusion_cluster_dashboard_payload() -> None:
    records = []
    for i in range(6):
        records.append(
            {
                "node": f"n{i}",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "success": True,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "fusion_mode_used": "research_opt",
                "fusion_cause_used": "sigma_drop",
                "fusion_terms_used": "success=0.5|failure=-0.4|drift=0.2|violation=-0.3",
                "fusion_prior_used": 0.1 + (i * 0.01),
                "timestamp": f"2026-02-14T1{i}:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )
    payload = build_payload(records, bucket_type="hour")
    panels = payload["panels"]
    assert "fusion_clusters" in panels
    assert isinstance(panels["fusion_clusters"], list)
