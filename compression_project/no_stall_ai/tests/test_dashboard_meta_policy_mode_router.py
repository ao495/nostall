from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_mode_router_t67() -> None:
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
                "meta_policy_mode_bias": 0.01 + (i * 0.002),
                "mode_after_meta_policy": "research_opt:balanced" if i < 3 else "research_opt:adaptive",
                "score_after_meta_policy_mode": 1.2 + (i * 0.02),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_mode_influence"]
    assert panel.get("mode_bias_avg") is not None
    assert panel.get("mode_switch_histogram") is not None

    html = render_html(payload)
    assert "Meta-Policy Mode Router (E8 v0.7)" in html
    assert "t67" in html
