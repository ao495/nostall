from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_xp_stability_panel_t59() -> None:
    records = []
    for i in range(10):
        records.append(
            {
                "node": f"n{i}",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "success": i % 2 == 0,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "fusion_xp_stability_index": 0.7 + (i * 0.01),
                "fusion_distribution_xp_alpha_gated": 0.05 + (i * 0.001),
                "fusion_distribution_xp_decay_gated": 0.85 + (i * 0.001),
                "fusion_distribution_xp_boost_gated": 0.01 + (i * 0.0005),
                "fusion_score_after_xp_stability_gate": 0.61 + (i * 0.01),
                "timestamp": f"2026-02-{10 + i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["fusion_propagation_xp"]
    assert panel.get("avg_xp_stability_index") is not None
    assert panel.get("latest_distribution_xp_alpha_gated") is not None
    assert panel.get("latest_distribution_xp_boost_gated") is not None
    assert panel.get("latest_score_after_xp_stability_gate") is not None

    html = render_html(payload)
    assert "XP Stability Gate (E7 v0.6)" in html
    assert "t59" in html

