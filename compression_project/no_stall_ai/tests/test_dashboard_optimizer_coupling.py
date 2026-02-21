from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_optimizer_coupling_panel_t72() -> None:
    records = []
    for i in range(6):
        records.append(
            {
                "node": f"n{i}",
                "mini_id": "m1",
                "strategy_mode": "robust_opt",
                "router_dominant_cause": "sigma_drop",
                "success": i % 2 == 0,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "optimizer_mode_v1_2": "momentum_boost" if i % 2 == 0 else "adam_like",
                "optimizer_direction_bias_v1_2": 0.003 + (i * 0.0005),
                "optimizer_coupling_effect_v1_2": 0.004 + (i * 0.0005),
                "score_after_optimizer_v1_2": 1.30 + (i * 0.02),
                "meta_policy_stability_feedback_v1_2": 0.82 - (i * 0.01),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["optimizer_coupling"]
    assert panel.get("mode_histogram_v1_2") is not None
    assert panel.get("avg_coupling_effect_v1_2") is not None
    assert panel.get("avg_score_after_optimizer_v1_2") is not None

    html = render_html(payload)
    assert "Optimizer Coupling Layer (E9 v1.2)" in html
    assert "t72" in html
