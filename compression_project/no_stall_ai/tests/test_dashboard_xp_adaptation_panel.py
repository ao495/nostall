from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_xp_adaptation_panel_t58() -> None:
    records = []
    for i in range(10):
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
                "fusion_distribution_xp_alpha": 0.08 + (i * 0.001),
                "fusion_distribution_xp_decay": 0.90 - (i * 0.001),
                "fusion_distribution_xp_adapted": 0.12 + (i * 0.002),
                "fusion_score_after_distribution_xp_adapted": 0.60 + (i * 0.01),
                "timestamp": f"2026-02-{10 + i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["fusion_propagation_xp"]
    assert panel.get("avg_distribution_xp_alpha") is not None
    assert panel.get("latest_distribution_xp_decay") is not None
    assert panel.get("avg_distribution_xp_adapted") is not None
    assert panel.get("latest_score_after_distribution_xp_adapted") is not None

    html = render_html(payload)
    assert "Propagation XP Adaptation (E7 v0.5)" in html
    assert "t58" in html

