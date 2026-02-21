from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_optimizer_stability_panel_t71() -> None:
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
                "smoothed_grad_norm": 0.20 + (i * 0.01),
                "smoothed_update_norm": 0.015 + (i * 0.001),
                "smoothed_param_norm": 1.00 + (i * 0.03),
                "effective_lr": 0.028 - (i * 0.001),
                "coherence_correction_mag": 0.002 + (i * 0.0002),
                "optimizer_stability_state": "Stable" if i < 4 else "Mild-drift",
                "score_after_optimizer_v1_1": 1.30 + (i * 0.02),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["optimizer_stability"]
    assert panel.get("avg_smoothed_update_norm") is not None
    assert panel.get("avg_effective_lr") is not None
    assert panel.get("optimizer_stability_state_histogram") is not None

    html = render_html(payload)
    assert "Optimizer Stability Layer (E9 v1.1)" in html
    assert "t71" in html
