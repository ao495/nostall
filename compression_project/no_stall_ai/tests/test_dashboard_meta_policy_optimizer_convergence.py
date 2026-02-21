from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_optimizer_convergence_panel_t73() -> None:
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
                "meta_policy_convergence_index": 0.70 + (i * 0.02),
                "meta_policy_convergence_class": "Stable" if i > 2 else "Mild",
                "optimizer_convergence_correction": 0.96 + (i * 0.005),
                "score_after_optimizer_v1_3": 1.33 + (i * 0.03),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_convergence"]
    assert panel.get("avg_meta_policy_convergence_index") is not None
    assert panel.get("avg_optimizer_convergence_correction") is not None
    assert panel.get("meta_policy_convergence_class_histogram") is not None

    html = render_html(payload)
    assert "Meta-Policy Convergence (E9 v1.3)" in html
    assert "t73" in html
