from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_transition_panel_t63() -> None:
    records = []
    for i in range(7):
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
                "meta_policy_phase": "Converging" if i < 3 else ("Adaptive Expansion" if i < 5 else "Turbulent"),
                "meta_policy_transitions": {
                    "transition_points": (
                        [{"t": i, "strength": 0.4, "reasons": [{"type": "regime_shift"}]}] if i in {3, 5} else []
                    )
                },
                "meta_policy_transition_intensity": {
                    "transition_rate": 0.1 + (i * 0.01),
                    "avg_transition_strength": 0.2 + (i * 0.02),
                    "phase_histogram": {"Converging": 1},
                },
                "meta_policy_vector": [0.1 * i, 0.2, -0.05],
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_transition"]
    assert panel.get("total_transition_points") is not None
    assert panel.get("phase_histogram") is not None
    assert panel.get("transition_rate_avg") is not None

    html = render_html(payload)
    assert "Meta-Policy Transition (E8 v0.3)" in html
    assert "t63" in html

