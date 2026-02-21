from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_fusion_pattern_influence_panel() -> None:
    records = []
    for i in range(8):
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
                "fusion_transition_prior_used": 0.02,
                "fusion_stability_index": 0.8,
                "fusion_stable_pattern_prior_used": 0.03 + (i * 0.001),
                "fusion_stable_pattern_top_id": "p1",
                "timestamp": f"2026-02-{10 + (i // 3):02d}T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )
    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_stable_pattern_influence" in panels
    inf = panels["fusion_stable_pattern_influence"]
    assert inf.get("mean_prior") is not None
    assert inf.get("latest_prior") is not None
    html = render_html(payload)
    assert "Fusion Stable Pattern Influence" in html
    assert "t48" in html

