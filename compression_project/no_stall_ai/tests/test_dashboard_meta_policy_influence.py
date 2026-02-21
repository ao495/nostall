from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_influence_panel_t65() -> None:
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
                "meta_policy_vector": [0.1 * i, 0.2, -0.05],
                "meta_policy_drift": {"avg_drift": 0.03 + (i * 0.003), "drift_accel": 0.01},
                "meta_policy_regime": "Adaptive",
                "meta_policy_stability_score": 0.78 - (i * 0.02),
                "meta_policy_transitions": {"transition_points": []},
                "meta_policy_phase": "Adaptive Expansion",
                "meta_policy_transition_intensity": {
                    "transition_rate": 0.08 + (i * 0.01),
                    "avg_transition_strength": 0.15 + (i * 0.01),
                    "phase_histogram": {"Adaptive Expansion": 1},
                },
                "meta_policy_stability_index": 0.75 - (i * 0.02),
                "meta_policy_forecast_next_transition_prob": 0.30 + (i * 0.03),
                "meta_policy_forecast_type": "regime_shift",
                "meta_policy_forecast_horizon": 5,
                "meta_policy_global_forecast_score": 0.72 - (i * 0.02),
                "meta_policy_global_forecast_driver": "meta_policy",
                "meta_policy_influence_raw": 0.6 - (i * 0.03),
                "meta_policy_influence_scale": 0.01 + (i * 0.001),
                "meta_policy_influence_distribution": {
                    "mini_policy_bias": 0.015,
                    "step_policy_bias": 0.01,
                    "mode_bias": 0.005,
                },
                "meta_policy_influence_score": 0.01 + (i * 0.001),
                "score_after_meta_policy_influence": 1.20 + (i * 0.01),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_influence"]
    assert panel.get("influence_avg") is not None
    assert panel.get("influence_latest") is not None
    assert panel.get("distribution_avg") is not None

    html = render_html(payload)
    assert "Meta-Policy Influence (E8 v0.5)" in html
    assert "t65" in html
