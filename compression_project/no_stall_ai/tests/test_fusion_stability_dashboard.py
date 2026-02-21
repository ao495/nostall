from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_fusion_stability_dashboard_panel() -> None:
    records = []
    for i in range(6):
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
                "fusion_stability_index": 0.8 - (i * 0.02),
                "timestamp": f"2026-02-14T1{i}:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )
    payload = build_payload(records, bucket_type="hour")
    panels = payload["panels"]
    assert "fusion_stability_stats" in panels
    assert "avg" in panels["fusion_stability_stats"]
    html = render_html(payload)
    assert "Fusion Stability Index" in html
    assert "t46" in html

