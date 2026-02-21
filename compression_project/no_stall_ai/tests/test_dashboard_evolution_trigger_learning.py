from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_evolution_trigger_learning_panel_t75() -> None:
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
                "evolution_reward": -0.01 + (i * 0.004),
                "evolution_trigger_xp": 0.05 + (i * 0.01),
                "evolution_trigger_raw": 0.30 + (i * 0.02),
                "evolution_trigger_adjustment": -0.005 + (i * 0.001),
                "evolution_trigger_final": 0.29 + (i * 0.02),
                "score_after_evolution_trigger_learning": 1.2 + (i * 0.03),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["evolution_trigger_learning"]
    assert panel.get("avg_evolution_reward") is not None
    assert panel.get("latest_evolution_trigger_final") is not None
    assert panel.get("avg_score_after_evolution_trigger_learning") is not None

    html = render_html(payload)
    assert "Evolution Trigger Learning (E10 v0.2)" in html
    assert "t75" in html
