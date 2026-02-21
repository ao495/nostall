from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_propagation_panel_t54() -> None:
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
                "fusion_propagation_bias": 0.02 if i < 4 else 0.04,
                "fusion_score_after_propagation": 0.5 + (i * 0.01),
                "fusion_stability_index": 0.8,
                "fusion_stable_pattern_temporal_weight": 0.7,
                "fusion_stable_pattern_drift": -0.03,
                "fusion_forecast_stability_index": 0.85,
                "fusion_global_stability": 0.78,
                "fusion_global_stability_class": "Stable",
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_propagation" in panels
    panel = panels["fusion_propagation"]
    assert panel.get("avg_propagation_bias") is not None
    assert panel.get("latest_score_after_propagation") is not None

    html = render_html(payload)
    assert "Stability Propagation Influence" in html
    assert "t54" in html

