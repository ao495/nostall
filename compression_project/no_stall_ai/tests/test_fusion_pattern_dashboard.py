from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_fusion_pattern_dashboard_panel() -> None:
    records = []
    for i in range(10):
        records.append(
            {
                "node": f"n{i}",
                "mini_id": "m1",
                "strategy_mode": "research_opt" if i < 6 else "creative_opt",
                "router_dominant_cause": "sigma_drop" if i < 6 else "law_reject",
                "success": True if i % 2 == 0 else False,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "patch_strategy": "schema_clamp",
                "fusion_mode_used": "research_opt" if i < 6 else "creative_opt",
                "fusion_cause_used": "sigma_drop" if i < 6 else "law_reject",
                "fusion_terms_used": "t1" if i < 6 else "t2",
                "fusion_prior_used": 0.1 + (0.01 * i),
                "fusion_transition_prior_used": 0.02,
                "fusion_stability_index": 0.80,
                "timestamp": f"2026-02-{10 + (i // 3):02d}T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )
    payload = build_payload(records, bucket_type="day")
    panels = payload["panels"]
    assert "fusion_stable_patterns" in panels
    assert isinstance(panels["fusion_stable_patterns"], list)
    html = render_html(payload)
    assert "Fusion Stable Patterns (E6)" in html
    assert "t47" in html

