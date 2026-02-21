from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_optimizer_panel_t70() -> None:
    records = []
    for i in range(7):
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
                "meta_policy_optimizer_loss": 0.45 - (i * 0.03),
                "meta_policy_optimizer_update_norm": 0.02 + (i * 0.002),
                "meta_policy_optimizer_param_norm": 1.10 + (i * 0.04),
                "score_after_meta_policy_optimizer": 1.25 + (i * 0.03),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_optimizer"]
    assert panel.get("avg_loss") is not None
    assert panel.get("latest_loss") is not None
    assert panel.get("avg_update_norm") is not None
    assert panel.get("avg_param_norm") is not None
    assert panel.get("avg_score_after_optimizer") is not None

    html = render_html(payload)
    assert "Meta-Policy Optimizer (E9 v1.0)" in html
    assert "t70" in html
