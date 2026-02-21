from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_forecast_influence_panel_t51() -> None:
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
                "fusion_mode_used": "research_opt",
                "fusion_cause_used": "sigma_drop",
                "fusion_terms_used": "t1",
                "fusion_prior_used": 0.1,
                "fusion_transition_prior_used": 0.02,
                "fusion_stability_index": 0.8,
                "fusion_stable_pattern_prior_used": 0.03,
                "fusion_stable_pattern_top_id": "p1",
                "fusion_stable_pattern_temporal_weight": 0.65,
                "fusion_stable_pattern_final_prior": 0.025,
                "fusion_stable_pattern_drift": -0.02,
                "fusion_stable_pattern_forecast": 0.7,
                "fusion_stable_pattern_forecast_prior_used": 0.007,
                "timestamp": f"2026-02-{10 + (i // 2):02d}T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_stable_pattern_forecast" in panels
    panel = panels["fusion_stable_pattern_forecast"]
    assert panel.get("avg_forecast_prior") is not None
    assert panel.get("latest_forecast_prior") is not None
    html = render_html(payload)
    assert "Fusion Stable Pattern Forecast Influence" in html
    assert "t51" in html
