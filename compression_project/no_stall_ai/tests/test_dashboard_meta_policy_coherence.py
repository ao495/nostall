from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_meta_policy_coherence_t68() -> None:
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
                "meta_policy_coherence_score": 0.55 + (i * 0.03),
                "meta_policy_coherence_state": "mixed" if i < 3 else "coherent",
                "meta_policy_self_audit_state": "Balanced_policy",
                "meta_policy_coherence_influence": 0.01 + (i * 0.001),
                "score_after_meta_policy_coherence": 1.1 + (i * 0.02),
                "timestamp": f"2026-02-1{i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["meta_policy_coherence"]
    assert panel.get("coherence_score_avg") is not None
    assert panel.get("self_audit_state_histogram") is not None

    html = render_html(payload)
    assert "Meta-Policy Coherence & Self-Audit (E8 v0.8)" in html
    assert "t68" in html

