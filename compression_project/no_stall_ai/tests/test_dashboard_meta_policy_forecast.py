from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_forecast_panel_t64() -> None:
    records = []
    for i in range(8):
        records.append(
            {
                "node": f"n{i}",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "success": i % 3 != 0,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "meta_policy_vector": [0.1 * i, 0.2, -0.05],
                "meta_policy_drift": {"avg_drift": 0.03 + (i * 0.002), "drift_accel": 0.01},
                "meta_policy_regime": "Adaptive",
                "meta_policy_stability_score": 0.8 - (i * 0.03),
                "meta_policy_transitions": {"transition_points": []},
                "meta_policy_phase": "Adaptive Expansion",
                "meta_policy_transition_intensity": {
                    "transition_rate": 0.08 + (i * 0.01),
                    "avg_transition_strength": 0.15 + (i * 0.01),
                    "phase_histogram": {"Adaptive Expansion": 1},
                },
                "meta_policy_stability_index": 0.78 - (i * 0.02),
                "meta_policy_forecast_next_transition_prob": 0.25 + (i * 0.04),
                "meta_policy_forecast_type": "regime_shift" if i < 4 else "drift_spike",
                "meta_policy_forecast_horizon": 6 - (i // 3),
                "meta_policy_global_forecast_score": 0.70 - (i * 0.03),
                "meta_policy_global_forecast_driver": "meta_policy",
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_forecast"]
    assert panel.get("avg_stability_index") is not None
    assert panel.get("latest_next_transition_prob") is not None
    assert panel.get("latest_global_forecast_score") is not None

    html = render_html(payload)
    assert "Meta-Policy Forecast (E8 v0.4)" in html
    assert "t64" in html
