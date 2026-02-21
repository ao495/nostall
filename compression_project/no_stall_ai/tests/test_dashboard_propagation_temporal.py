from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_propagation_temporal_panel_t56() -> None:
    records = []
    for i in range(8):
        records.append(
            {
                "node": f"n{i}",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "success": True if i % 2 == 0 else False,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "fusion_propagation_temporal_weight": 0.6,
                "fusion_mini_policy_bias_final": 0.015,
                "fusion_step_policy_bias_final": 0.01,
                "fusion_mode_policy_bias_final": 0.005,
                "fusion_score_after_policy_distribution": 0.55 + (i * 0.01),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_propagation_temporal" in panels
    panel = panels["fusion_propagation_temporal"]
    assert panel.get("temporal_weight_avg") is not None
    assert panel.get("latest_score_after_policy_distribution") is not None

    html = render_html(payload)
    assert "Propagation Temporal Learning (E7 v0.3)" in html
    assert "t56" in html

