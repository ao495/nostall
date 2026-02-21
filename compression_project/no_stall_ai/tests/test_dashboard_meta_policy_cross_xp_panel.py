from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_cross_xp_panel_t66() -> None:
    records = []
    for i in range(6):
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
                "meta_policy_cross_xp_influence_raw": 0.6 - (i * 0.02),
                "meta_policy_cross_xp_influence_gated": 0.01 + (i * 0.0005),
                "xp_alpha_after_meta_policy": 0.10 + (i * 0.002),
                "xp_decay_after_meta_policy": 0.90 - (i * 0.002),
                "xp_boost_after_meta_policy": 0.02 + (i * 0.001),
                "score_after_meta_policy_cross_xp": 1.2 + (i * 0.02),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_cross_influence"]
    assert panel.get("gated_avg") is not None
    assert panel.get("xp_alpha_avg") is not None
    assert panel.get("score_after_cross_avg") is not None

    html = render_html(payload)
    assert "Meta-Policy Cross Influence (E8 v0.6)" in html
    assert "t66" in html
