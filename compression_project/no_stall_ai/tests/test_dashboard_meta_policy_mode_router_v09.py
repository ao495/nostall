from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_mode_router_v09_t69() -> None:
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
                "meta_policy_mode_bias": 0.01 + (i * 0.001),
                "meta_policy_mode_bias_coherence": 0.003 if i >= 3 else -0.003,
                "meta_policy_mode_bias_self_audit": 0.001,
                "meta_policy_mode_bias_v0_9": 0.012 + (i * 0.001),
                "mode_after_meta_policy": "research_opt:balanced",
                "mode_after_meta_policy_v0_9": "research_opt:adaptive" if i >= 3 else "research_opt:balanced",
                "score_after_meta_policy_mode": 1.1 + (i * 0.01),
                "score_after_meta_policy_v0_9": 1.12 + (i * 0.012),
                "meta_policy_coherence_state": "coherent" if i >= 3 else "mixed",
                "meta_policy_self_audit_state": "Balanced_policy",
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_mode_influence"]
    assert panel.get("mode_bias_v0_9_avg") is not None
    assert panel.get("coherence_state_histogram") is not None
    assert panel.get("mode_switch_histogram_v0_9") is not None

    html = render_html(payload)
    assert "Meta-Policy Coherence \u2192 Mode Router Influence (E8 v0.9)" in html
    assert "t69" in html

