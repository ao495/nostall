from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_fusion_transition_dashboard_payload_and_html() -> None:
    records = []
    # Bucket 1: combo A dominates
    for i in range(5):
        records.append(
            {
                "node": f"n{i}",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "success": True if i % 2 == 0 else False,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "fusion_mode_used": "research_opt",
                "fusion_cause_used": "sigma_drop",
                "fusion_terms_used": "t1",
                "fusion_prior_used": 0.1,
                "timestamp": f"2026-02-10T10:0{i}:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )
    # Bucket 2: combo B dominates and success jumps
    for i in range(5):
        records.append(
            {
                "node": f"m{i}",
                "mini_id": "m1",
                "strategy_mode": "creative_opt",
                "router_dominant_cause": "law_reject",
                "success": True,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "fusion_mode_used": "creative_opt",
                "fusion_cause_used": "law_reject",
                "fusion_terms_used": "t2",
                "fusion_prior_used": 0.2,
                "timestamp": f"2026-02-11T10:0{i}:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_transitions" in panels
    assert isinstance(panels["fusion_transitions"], list)
    assert "fusion_transition_prior_stats" in panels
    assert "avg" in panels["fusion_transition_prior_stats"]

    html = render_html(payload)
    assert "Fusion Transition Points" in html
    assert "Fusion Transition Prior" in html
    assert "t44" in html
