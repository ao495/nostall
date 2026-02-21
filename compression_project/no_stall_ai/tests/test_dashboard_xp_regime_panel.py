from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_dashboard_xp_regime_panel_t60() -> None:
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
                "fusion_xp_regime": "A" if i < 3 else ("B" if i < 7 else "C"),
                "fusion_distribution_xp_alpha_regime": 0.05 + (i * 0.002),
                "fusion_distribution_xp_decay_regime": 0.82 + (i * 0.003),
                "fusion_distribution_xp_boost_regime": 0.01 + (i * 0.001),
                "fusion_score_after_xp_regime": 0.60 + (i * 0.01),
                "timestamp": f"2026-02-{10 + i}T12:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        )

    payload = build_payload(records, bucket_type="day")
    panel = payload["panels"]["fusion_propagation_xp"]
    assert panel.get("xp_regime_count") is not None
    assert panel.get("latest_xp_regime") in {"A", "B", "C"}
    assert panel.get("avg_distribution_xp_alpha_regime") is not None
    assert panel.get("latest_score_after_xp_regime") is not None

    html = render_html(payload)
    assert "XP Regime Adaptive Control (E7 v0.7)" in html
    assert "t60" in html

