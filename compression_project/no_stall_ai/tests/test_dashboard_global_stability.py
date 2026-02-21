from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_global_stability_panel_t53() -> None:
    records = []
    for i in range(6):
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
                "fusion_stability_index": 0.7 + (i * 0.01),
                "fusion_stable_pattern_temporal_weight": 0.6,
                "fusion_stable_pattern_drift": -0.02,
                "fusion_forecast_stability_index": 0.8,
                "fusion_global_stability": 0.72 + (i * 0.01),
                "fusion_global_stability_class": "Moderate" if i < 3 else "Stable",
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_global_stability" in panels
    gs = panels["fusion_global_stability"]
    assert gs.get("avg") is not None
    assert gs.get("class_distribution") is not None
    assert gs.get("components") is not None

    html = render_html(payload)
    assert "Global Stability (E6 Final)" in html
    assert "t53" in html
