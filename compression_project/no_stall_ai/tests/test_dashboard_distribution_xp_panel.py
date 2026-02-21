from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_distribution_xp_panel_t57() -> None:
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
                "fusion_distribution_reward": 0.02,
                "fusion_distribution_xp": 0.1 + (i * 0.001),
                "fusion_distribution_xp_boost": 0.02,
                "fusion_score_after_distribution_xp": 0.60 + (i * 0.01),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_propagation_xp" in panels
    panel = panels["fusion_propagation_xp"]
    assert panel.get("avg_distribution_xp") is not None
    assert panel.get("latest_score_after_distribution_xp") is not None

    html = render_html(payload)
    assert "Propagation XP Learning (E7 v0.4)" in html
    assert "t57" in html

