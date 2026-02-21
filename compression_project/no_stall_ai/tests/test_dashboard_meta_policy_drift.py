from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_drift_panel_t62() -> None:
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
                "meta_policy_vector": [0.1 * i, 0.2, -0.1, 0.05],
                "meta_policy_drift": {"avg_drift": 0.02 + (i * 0.01), "drift_accel": 0.005 * i},
                "meta_policy_regime": "Stable" if i < 3 else "Adaptive",
                "meta_policy_stability_score": 0.8 - (i * 0.05),
                "fusion_xp_regime": "A",
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_drift"]
    assert panel.get("avg_drift") is not None
    assert panel.get("latest_stability_score") is not None
    assert panel.get("regime_histogram") is not None

    html = render_html(payload)
    assert "Meta-Policy Drift (E8 v0.2)" in html
    assert "t62" in html

